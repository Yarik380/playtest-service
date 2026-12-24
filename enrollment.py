"""Изменение условий набора в рамках транзакции обработчика."""

from datetime import date

from fastapi import HTTPException


def owned_game(db, game_id, owner):
    game = db.execute(
        "SELECT * FROM games WHERE id=? AND owner=?",
        (game_id, owner),
    ).fetchone()
    if not game:
        raise HTTPException(403, "Только автор может изменить набор")
    return game


def participant_count(db, game_id):
    return db.execute(
        "SELECT COUNT(*) FROM entries WHERE game=?",
        (game_id,),
    ).fetchone()[0]


def update_limits(db, game_id, owner, form):
    owned_game(db, game_id, owner)
    try:
        deadline = date.fromisoformat(form.get("deadline", ""))
        slots = int(form.get("slots", ""))
    except ValueError:
        return "Проверьте дату и число мест."
    if deadline < date.today():
        return "Выберите сегодняшнюю или более позднюю дату."
    if not 1 <= slots <= 100:
        return "Допустимо от 1 до 100 мест."
    if slots < participant_count(db, game_id):
        return "Уже записалось больше игроков. Их места сохранены."
    db.execute(
        "UPDATE games SET slots=?, deadline=? WHERE id=? AND owner=?",
        (slots, deadline.isoformat(), game_id, owner),
    )
    return "Срок и число мест обновлены."


def toggle(db, game_id, owner):
    game = owned_game(db, game_id, owner)
    if game["paused"]:
        if game["deadline"] < date.today().isoformat():
            return "Для возобновления продлите срок записи."
        if participant_count(db, game_id) >= game["slots"]:
            return "Свободных мест нет. Сначала увеличьте лимит."
    db.execute(
        "UPDATE games SET paused=? WHERE id=? AND owner=?",
        (int(not game["paused"]), game_id, owner),
    )
    if game["paused"]:
        return "Запись возобновлена."
    return "Запись приостановлена. Участники могут отправлять отзывы."


def leave(db, game_id, tester):
    deleted = db.execute(
        "DELETE FROM entries WHERE game=? AND tester=? AND score IS NULL",
        (game_id, tester),
    )
    if deleted.rowcount:
        return "Запись отменена. Место снова доступно для набора."
    return "Отменить можно только свою запись до отправки отзыва."


def manage(action, db, game_id, user, form):
    uid = user["id"]
    if action == "leave" and user["role"] == "tester":
        return leave(db, game_id, uid)
    if user["role"] != "dev":
        raise HTTPException(403, "Требуется профиль разработчика")
    if action == "limits":
        return update_limits(db, game_id, uid, form)
    if action == "toggle":
        return toggle(db, game_id, uid)
    raise HTTPException(404)
