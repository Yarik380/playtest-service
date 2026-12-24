from enrollment import manage
from datetime import date, timedelta
import os
import secrets
import sqlite3


from urllib.parse import urlparse

import bcrypt
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from storage import database, templates, root
from reports import router, portfolio
from starlette.middleware.sessions import SessionMiddleware

platforms = ("ПК", "Android", "iOS", "Браузер")

app = FastAPI(title="Пробный запуск")
app.mount("/static", StaticFiles(directory=root / "static"), name="static")
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SECRET_KEY") or secrets.token_hex(),
    same_site="lax",
    https_only=os.getenv("HTTPS_ONLY") == "1",
)
app.include_router(router)
page = templates.get_template("index.html")


def redirect(request, message="", path="/"):
    request.session["message"] = message
    return RedirectResponse(path, 303)


@app.get("/", response_class=HTMLResponse)
def index(request: Request, genre: str = "", platform: str = "", mine: bool = False):
    uid = request.session.get("uid")
    token = request.session.setdefault("csrf", secrets.token_hex())
    with database() as db:
        user = db.execute(
            """SELECT *, (SELECT count(*) FROM entries WHERE tester=users.id
                          AND rewarded=1) AS points FROM users WHERE id=?""",
            (uid,),
        ).fetchone()
        games = db.execute(
            """SELECT g.*, u.name, e.tester, e.score, e.rewarded,
            (SELECT count(*) FROM entries WHERE game=g.id) AS taken
            FROM games g JOIN users u ON g.owner=u.id
            LEFT JOIN entries e ON e.game=g.id AND e.tester=?
            WHERE (?='' OR genre=?) AND (?='' OR platform=?) AND (?=0 OR owner=? OR e.tester IS NOT NULL)
            ORDER BY g.id DESC""",
            (uid, genre, genre, platform, platform, mine, uid),
        ).fetchall()
        genres = [
            r[0] for r in db.execute("SELECT DISTINCT genre FROM games ORDER BY genre")
        ]
        reports = db.execute(
            """SELECT e.*, name FROM entries e JOIN games ON game=games.id
            JOIN users ON tester=users.id WHERE owner=? AND score IS NOT NULL""",
            (uid,),
        ).fetchall()
        summary = portfolio(db, uid) if user and user["role"] == "dev" else None
    return page.render(
        summary=summary,
        user=user,
        games=games,
        genres=genres,
        genre=genre,
        mine=mine,
        platform=platform,
        platforms=platforms,
        today=date.today().isoformat(),
        default_date=(date.today() + timedelta(days=14)).isoformat(),
        reports=reports,
        token=token,
        message=request.session.pop("message", ""),
    )


@app.post("/{action}")
async def process(action: str, request: Request):
    form = await request.form()
    if not request.session.get("csrf") or form.get("csrf") != request.session["csrf"]:
        raise HTTPException(403, "Обновите страницу")

    def field(key, limit=120):
        value = form.get(key, "").strip()
        if not value or len(value) > limit:
            raise ValueError
        return value

    uid = request.session.get("uid")
    try:
        with database() as db:
            if action == "logout":
                request.session.clear()
                return redirect(request)
            if action in ("login", "register"):
                name = field("name", 32)
                password = form.get("password", "").encode()
                if not 8 <= len(password) <= 72:
                    return redirect(request, "Пароль должен занимать от 8 до 72 байт.")
                if action == "register":
                    hashed = bcrypt.hashpw(password, bcrypt.gensalt())
                    uid = db.execute(
                        "INSERT INTO users(name, password, role) VALUES(?,?,?)",
                        (name, hashed, field("role")),
                    ).lastrowid
                else:
                    row = db.execute(
                        "SELECT * FROM users WHERE name=?", (name,)
                    ).fetchone()
                    if not row or not bcrypt.checkpw(password, row["password"]):
                        return redirect(request, "Проверьте логин и пароль.")
                    uid = row["id"]
                request.session.clear()
                request.session["uid"] = uid
                return redirect(request)
            user = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            if not user:
                raise HTTPException(401)
            db.execute("BEGIN IMMEDIATE")
            if action == "publish" and user["role"] == "dev":
                url = field("url", 500)
                if urlparse(url).scheme != "https" or not urlparse(url).hostname:
                    return redirect(request, "Нужна HTTPS-ссылка на страницу игры.")
                deadline = date.fromisoformat(field("deadline"))
                if deadline < date.today() or field("platform") not in platforms:
                    return redirect(
                        request, "Проверьте платформу и дату окончания набора."
                    )
                db.execute(
                    "INSERT INTO games(owner,title,genre,task,url,slots,platform,deadline) VALUES(?,?,?,?,?,?,?,?)",
                    (
                        uid,
                        field("title"),
                        field("genre", 35),
                        field("task", 900),
                        url,
                        int(field("slots")),
                        field("platform"),
                        deadline.isoformat(),
                    ),
                )
                return redirect(request, "Набор открыт.")
            game = int(field("game"))
            if action in ("toggle", "limits", "leave"):
                message = manage(action, db, game, user, form)
                return redirect(
                    request, message, "/" if action == "leave" else "/?mine=true"
                )
            if action == "reward":
                result = db.execute(
                    """UPDATE entries SET rewarded=1 WHERE game=? AND tester=?
                    AND score IS NOT NULL AND rewarded=0 AND game IN
                    (SELECT id FROM games WHERE owner=?)""",
                    (game, int(field("tester")), uid),
                )
            elif user["role"] == "tester" and action == "join":
                result = db.execute(
                    """INSERT INTO entries(game,tester) SELECT id,? FROM games
                    WHERE id=? AND paused=0 AND deadline>=? AND slots>(SELECT count(*) FROM entries WHERE game=?)""",
                    (uid, game, date.today().isoformat(), game),
                )
            elif user["role"] == "tester" and action == "review":
                result = db.execute(
                    """UPDATE entries SET score=?,liked=?,issue=? WHERE
                    game=? AND tester=? AND score IS NULL""",
                    (
                        int(field("score")),
                        field("liked", 600),
                        field("issue", 600),
                        game,
                        uid,
                    ),
                )
            else:
                raise HTTPException(403)
            if not result.rowcount:
                return redirect(
                    request, "Действие недоступно. Проверьте запись и свободные места."
                )
            return redirect(request, "Изменения сохранены.", "/?mine=true")
    except (ValueError, sqlite3.IntegrityError, OverflowError):
        return redirect(
            request, "Проверьте поля. Возможно, логин или место уже заняты."
        )
