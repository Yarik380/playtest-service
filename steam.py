"""Сводки отзывов Steam через API SteamSpy с локальным резервом."""

import csv
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from time import monotonic

import httpx

API = "https://steamspy.com/api.php"
SNAPSHOT = Path(__file__).parent / "data" / "steam_indie_games.csv"


@dataclass(frozen=True)
class Reference:
    appid: int
    name: str
    positive: int
    negative: int
    origin: str

    @property
    def total(self):
        return self.positive + self.negative

    @property
    def share(self):
        if self.total:
            return round(100 * self.positive / self.total, 1)
        return None


@lru_cache(maxsize=1)
def catalog():
    with SNAPSHOT.open(encoding="utf-8-sig", newline="") as stream:
        return {int(row["appid"]): row for row in csv.DictReader(stream)}


def offline(appid):
    row = catalog().get(appid)
    if row is None:
        return None
    return Reference(
        appid,
        row["name"],
        int(row["positive_reviews"]),
        int(row["negative_reviews"]),
        "Снимок CSV от " + row["collected_at"],
    )


def parse(data, appid):
    if not isinstance(data, dict) or int(data["appid"]) != appid:
        raise ValueError("Нет такой игры")
    positive = int(data["positive"])
    negative = int(data["negative"])
    if min(positive, negative) < 0 or not data["name"]:
        raise ValueError("Некорректная статистика")
    return Reference(appid, data["name"], positive, negative, "SteamSpy API")


@lru_cache(maxsize=128)
def fetch(appid, interval):
    """Номер пятиминутного интервала входит в ключ кэша."""
    response = httpx.get(
        API,
        params={"request": "appdetails", "appid": appid},
        timeout=5,
    )
    response.raise_for_status()
    return parse(response.json(), appid)


def lookup(appid):
    try:
        return fetch(appid, int(monotonic() // 300))
    except (httpx.HTTPError, ValueError, TypeError, KeyError, OverflowError):
        return offline(appid)
