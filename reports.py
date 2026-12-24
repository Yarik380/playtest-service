"""Личный кабинет автора теста и выгрузка обезличенных отзывов."""

from datetime import date

import csv
import io
from collections import Counter
from statistics import mean, median

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response

from storage import database, templates
from steam import catalog, lookup

router = APIRouter()
page = templates.get_template("report.html")
PRICE = 250
PAYOUT = 200


def load_game(game_id, owner):
    if owner is None:
        raise HTTPException(401, "Войдите в профиль")
    with database() as db:
        game = db.execute(
            "SELECT * FROM games WHERE id=? AND owner=?", (game_id, owner)
        ).fetchone()
        if game is None:
            raise HTTPException(404, "Тест не найден")
        rows = db.execute(
            """SELECT score, liked, issue, rewarded
               FROM entries WHERE game=? ORDER BY tester""",
            (game_id,),
        ).fetchall()
    return game, rows


def percent(part, total):
    if not total:
        return None
    return round(part * 100 / total, 1)


def summarize(game, rows):
    scores = [row["score"] for row in rows if row["score"] is not None]
    accepted = sum(row["rewarded"] for row in rows)
    histogram = Counter(scores)
    count = len(scores)
    return {
        "free": game["slots"] - len(rows),
        "joined": len(rows),
        "answered": count,
        "waiting": len(rows) - count,
        "pending": count - accepted,
        "completion": percent(count, len(rows)),
        "accepted": accepted,
        "cost": accepted * PRICE,
        "fee": accepted * (PRICE - PAYOUT),
        "payout": accepted * PAYOUT,
        "limit": game["slots"] * PRICE,
        "mean": round(mean(scores), 2) if scores else None,
        "median": median(scores) if scores else None,
        "high": percent(histogram[4] + histogram[5], count),
        "distribution": [
            (score, histogram[score], percent(histogram[score], count))
            for score in range(5, 0, -1)
        ],
    }


@router.get("/reports/{game_id}", response_class=HTMLResponse)
def dashboard(
    request: Request,
    game_id: int,
    appid: int | None = Query(None, ge=1, le=2147483647),
):
    game, rows = load_game(game_id, request.session.get("uid"))
    return page.render(
        game=game,
        stats=summarize(game, rows),
        appid=appid,
        reference=lookup(appid) if appid else None,
        choices=sorted(catalog().values(), key=lambda row: row["name"].casefold()),
    )


def safe_cell(value):
    """Не позволяем таблице исполнить формулу из пользовательского текста."""
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def export_rows(rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter=";")
    writer.writerow(["Оценка", "Понравилось", "Трудности", "Принят", "Стоимость, руб."])
    for row in rows:
        if row["score"] is None:
            continue
        writer.writerow(
            [
                row["score"],
                safe_cell(row["liked"]),
                safe_cell(row["issue"]),
                "Да" if row["rewarded"] else "Нет",
                PRICE if row["rewarded"] else 0,
            ]
        )
    return stream.getvalue().encode("utf-8-sig")


@router.get("/exports/{game_id}")
def download(request: Request, game_id: int):
    game, rows = load_game(game_id, request.session.get("uid"))
    filename = f"feedback-{game['id']}.csv"
    return Response(
        content=export_rows(rows),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


def portfolio(db, owner):
    """Сводка по всем наборам автора, независимо от фильтров каталога."""
    rows = db.execute(
        """SELECT g.id, g.slots, g.deadline, g.paused,
                  COUNT(e.tester) AS joined,
                  COUNT(e.score) AS submitted,
                  COALESCE(SUM(e.rewarded), 0) AS accepted
           FROM games g
           LEFT JOIN entries e ON e.game=g.id
           WHERE g.owner=?
           GROUP BY g.id""",
        (owner,),
    ).fetchall()
    if not rows:
        return None
    joined = sum(row["joined"] for row in rows)
    submitted = sum(row["submitted"] for row in rows)
    accepted = sum(row["accepted"] for row in rows)
    capacity = sum(row["slots"] for row in rows)
    today = date.today().isoformat()
    open_games = [
        row
        for row in rows
        if not row["paused"]
        and row["deadline"] >= today
        and row["joined"] < row["slots"]
    ]
    open_slots = sum(row["slots"] - row["joined"] for row in open_games)
    return {
        "games": len(rows),
        "active": len(open_games),
        "available": open_slots,
        "capacity": capacity,
        "signed": joined,
        "submitted": submitted,
        "waiting": submitted - accepted,
        "accepted": accepted,
        "cost": accepted * PRICE,
        "budget": capacity * PRICE,
        "commission": accepted * (PRICE - PAYOUT),
    }
