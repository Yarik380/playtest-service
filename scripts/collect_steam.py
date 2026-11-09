"""
Сбор реальных данных об инди-играх в Steam.

Что делает:
  1. Берёт список игр с тегом Indie из SteamSpy. В нём уже есть число
     положительных и отрицательных отзывов и оценка числа владельцев.
  2. Случайно выбирает часть из них и для каждой запрашивает карточку
     в Steam Store API (дата выхода, жанры, цена, есть ли демо, есть ли русский язык).
  3. Оставляет игры, вышедшие в нужные годы.

Результат: data/steam_indie_games.csv

Запуск из корня репозитория:
    python scripts/collect_steam.py --sample 1500 --years 2024 2025 2026

Скрипт работает долго (Steam ограничивает частоту запросов): на 1500 игр
уходит около 40 минут. Ответы кэшируются в data/cache/, поэтому при обрыве
можно просто запустить скрипт снова — он продолжит с того же места.
"""

import argparse
import json
import random
import re
import time
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CACHE = DATA / "cache"

STEAMSPY_TAG_URL = "https://steamspy.com/api.php?request=tag&tag=Indie"
APPDETAILS_URL = "https://store.steampowered.com/api/appdetails"

EARLY_ACCESS_GENRE_ID = "70"
DELAY_SEC = 1.6  # Steam допускает примерно 200 запросов за 5 минут


class CachedClient:
    """HTTP-клиент с паузой между запросами и кэшем ответов на диске."""

    def __init__(self, cache_dir: Path, delay: float = DELAY_SEC):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.delay = delay
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "playtest-service-student-project"

    def get_json(self, key: str, url: str, params: dict | None = None):
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))

        for attempt in range(3):
            time.sleep(self.delay)
            try:
                response = self.session.get(url, params=params, timeout=30)
                if response.status_code == 429:  # слишком часто — ждём дольше
                    time.sleep(60)
                    continue
                response.raise_for_status()
                data = response.json()
                path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                return data
            except (requests.RequestException, ValueError) as error:
                print(f"  ошибка ({attempt + 1}/3) {url}: {error}")
                time.sleep(5)
        return None


def parse_release_date(text: str) -> date | None:
    """Steam отдаёт даты в разных форматах: 'Aug 6, 2020', '6 Aug, 2020', 'Aug 2020'."""
    text = text.strip().replace(",", "")
    for fmt in ("%b %d %Y", "%d %b %Y", "%B %d %Y", "%d %B %Y", "%b %Y", "%B %Y", "%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def parse_owners(text: str) -> tuple[int | None, int | None]:
    """SteamSpy отдаёт владельцев диапазоном: '20,000 .. 50,000'."""
    numbers = [int(n.replace(",", "")) for n in re.findall(r"[\d,]+", text or "") if n.strip(",")]
    return (numbers[0], numbers[1]) if len(numbers) == 2 else (None, None)


def parse_game(appid: int, details: dict, spy: dict) -> dict:
    release = details.get("release_date", {})
    released = parse_release_date(release.get("date", ""))
    genres = [g["description"] for g in details.get("genres", [])]
    genre_ids = [str(g["id"]) for g in details.get("genres", [])]
    languages = re.sub(r"<[^>]+>", "", details.get("supported_languages", ""))
    price = details.get("price_overview") or {}
    positive = int(spy.get("positive") or 0)
    negative = int(spy.get("negative") or 0)
    owners_min, owners_max = parse_owners(spy.get("owners", ""))

    return {
        "appid": appid,
        "name": details.get("name"),
        "developer": "; ".join(details.get("developers", [])),
        "publisher": "; ".join(details.get("publishers", [])),
        "release_date": released.isoformat() if released else None,
        "release_year": released.year if released else None,
        "genres": "; ".join(genres),
        "is_early_access": EARLY_ACCESS_GENRE_ID in genre_ids,
        "is_free": details.get("is_free", False),
        "price_usd": price.get("initial", 0) / 100 if price else 0.0,
        "has_demo": bool(details.get("demos")),
        "supports_russian": "Russian" in languages,
        "total_reviews": positive + negative,
        "positive_reviews": positive,
        "negative_reviews": negative,
        "owners_min": owners_min,
        "owners_max": owners_max,
        "collected_at": date.today().isoformat(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sample", type=int, default=1500,
                        help="сколько случайных инди-игр проверить")
    parser.add_argument("--years", type=int, nargs="+", default=[2024, 2025, 2026],
                        help="годы выхода, которые оставить")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    client = CachedClient(CACHE)

    print("Загружаю список инди-игр из SteamSpy...")
    tag_data = client.get_json("steamspy_tag_indie", STEAMSPY_TAG_URL)
    if not tag_data:
        raise SystemExit("Не удалось получить список из SteamSpy — попробуйте позже.")
    appids = sorted(int(a) for a in tag_data)
    print(f"Инди-игр в SteamSpy: {len(appids)}")

    random.seed(args.seed)
    sample = random.sample(appids, min(args.sample, len(appids)))

    rows = []
    for i, appid in enumerate(sample, 1):
        if i % 50 == 0:
            print(f"  проверено {i}/{len(sample)}, подходящих игр: {len(rows)}", flush=True)
        payload = client.get_json(f"app_{appid}", APPDETAILS_URL,
                                  {"appids": appid, "l": "english", "cc": "us"})
        entry = (payload or {}).get(str(appid), {})
        if not entry.get("success") or entry["data"].get("type") != "game":
            continue
        details = entry["data"]
        if details.get("release_date", {}).get("coming_soon"):
            continue
        released = parse_release_date(details.get("release_date", {}).get("date", ""))
        if not released or released.year not in args.years:
            continue

        rows.append(parse_game(appid, details, tag_data.get(str(appid), {})))

    df = pd.DataFrame(rows)
    out = DATA / "steam_indie_games.csv"
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"Готово: {len(df)} игр -> {out}")


if __name__ == "__main__":
    main()
