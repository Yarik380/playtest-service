import os
import re
import tempfile
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as tmp:
    os.environ["DB_PATH"] = tmp + "/test.db"
    from main import app

    def send(client, action, **data):
        token = re.search('name="csrf" value="([^"]+)', client.get("/").text)[1]
        response = client.post("/" + action, data=dict(csrf=token, **data))
        assert response.status_code == 200
        return response.text

    dev, player, other = [TestClient(app) for _ in range(3)]
    for client, name, role in [
        (dev, "demo", "dev"),
        (player, "test", "tester"),
        (other, "second", "tester"),
    ]:
        send(client, "register", name=name, role=role, password="example-pass")
    assert "Mechaterra" in send(
        dev,
        "publish",
        title="Mechaterra",
        genre="Пазл",
        slots=1,
        task="Проверить обучение",
        url="https://example.org",
        platform="ПК",
        deadline="2099-12-31",
    )
    assert "Открыть страницу" in send(player, "join", game=1)
    assert "недоступно" in send(other, "join", game=1)
    send(player, "review", game=1, score=4, liked="Графика", issue="Мелкий текст")
    assert "Мелкий текст" in dev.get("/").text
    assert "Мелкий текст" not in other.get("/").text
    send(dev, "reward", game=1, tester=2)
    assert "Рейтинг 1" in player.get("/").text
    assert "недоступно" in send(dev, "reward", game=1, tester=2)
    assert "Стоимость 250 ₽" in dev.get("/").text
    assert "200 ₽ (демо)" in player.get("/").text
    assert "Mechaterra" not in other.get("/?platform=iOS").text
    assert "Mechaterra" in other.get("/?platform=ПК").text
    assert dev.get("/reports/1").status_code == 200
    assert "Мелкий текст" in dev.get("/exports/1").content.decode("utf-8-sig")
    assert player.get("/reports/1").status_code == 404
    assert other.get("/exports/1").status_code == 404
    assert "приостановлена" in send(dev, "toggle", game=1)
    send(dev, "limits", game=1, slots=2, deadline="2099-12-31")
    assert "недоступно" in send(other, "join", game=1)
    send(dev, "toggle", game=1)
    assert "Открыть страницу" in send(other, "join", game=1)
    assert "Уже записалось" in send(
        dev, "limits", game=1, slots=1, deadline="2099-12-31"
    )
    assert "Запись отменена" in send(other, "leave", game=1)
    assert "только свою" in send(player, "leave", game=1)
    from unittest.mock import patch
    from steam import catalog

    with patch("steam.fetch", side_effect=ValueError):
        assert (
            "Снимок CSV"
            in dev.get("/reports/1?appid=" + str(next(iter(catalog())))).text
        )
    print("OK")
