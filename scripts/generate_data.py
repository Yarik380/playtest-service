"""
Генерация данных для анализа жизнеспособности сервиса плейтестов для инди-игр.

Создаёт в папке data/ (запуск из корня репозитория: python scripts/generate_data.py):
  real_steam_releases.csv   — реальные данные: релизы в Steam по годам
  real_market_russia.csv    — реальные показатели рынка РФ (с источниками)
  real_competitors.csv      — реальные цены конкурентов, переведённые в рубли
  survey_developers.csv     — синтетический опрос инди-разработчиков (n=200)
  survey_testers.csv        — синтетический опрос потенциальных тестеров (n=500)

Синтетические опросы генерируются с фиксированным seed, поэтому результат
воспроизводим. Все допущения вынесены в константы ниже и описаны в README.
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_DEVELOPERS = 200
N_TESTERS = 500
USD_RUB = 80.56  # курс ЦБ РФ на 02.11.2026

OUT = Path(__file__).resolve().parent.parent / "data"
CHECKED = "2026-11-06"  # дата проверки реальных источников
rng = np.random.default_rng(SEED)

GENRES = ["Экшен", "RPG", "Стратегия", "Головоломка", "Казуальная",
          "Симулятор", "Хоррор", "Платформер", "Визуальная новелла", "Рогалик"]

# Допущение: разработчики чаще делают хорроры, платформеры и новеллы
# (дешёвые в производстве жанры), а игроки чаще любят экшен, RPG и стратегии.
# Разница нужна, чтобы проверить, хватит ли тестеров в каждом жанре.
DEV_GENRE_P = [0.13, 0.09, 0.07, 0.10, 0.10, 0.10, 0.14, 0.11, 0.09, 0.07]
TESTER_GENRE_P = [0.22, 0.17, 0.13, 0.07, 0.09, 0.09, 0.08, 0.05, 0.04, 0.06]


# ---------------------------------------------------------------- реальные данные

def real_steam_releases() -> pd.DataFrame:
    # steampageanalyzer.com (сводная таблица по годам) и SteamDB через GamingOnLinux.
    # Трекеры считают немного по-разному, поэтому храним оба ряда.
    years = list(range(2015, 2026))
    spa = [2821, 4651, 6927, 8866, 8067, 9642, 11224, 12252, 14041, 18516, 21406]
    steamdb = {2023: 14111, 2024: 18558, 2025: 19008}
    return pd.DataFrame({
        "year": years,
        "releases_steampageanalyzer": spa,
        "releases_steamdb": [steamdb.get(y) for y in years],
        "checked_date": CHECKED,
    })


def real_market_russia() -> pd.DataFrame:
    rows = [
        ("Игровые компании в России", 623, "шт.", 2025,
         "АКИ", "https://wnhub.io/ru/news/other/item-52233"),
        ("Из них разработчики и издатели", 500, "шт.", 2025,
         "АКИ", "https://wnhub.io/ru/news/other/item-52233"),
        ("Сотрудников в российском геймдеве", 11800, "чел.", 2025,
         "АКИ", "https://wnhub.io/ru/news/other/item-52233"),
        ("Игр выпущено российскими студиями", 9200, "шт.", 2025,
         "АКИ", "https://wnhub.io/ru/news/other/item-52233"),
        ("Доля инди-студий на рынке разработки", 0.95, "доля", 2026,
         "РБК через Хабр", "https://habr.com/ru/news/1007704"),
        ("Расходы россиян на игры", 175e9, "руб.", 2025,
         "РВИ и НАФИ", "https://habr.com/ru/articles/1003010"),
        ("Играют регулярно или время от времени", 88e6, "чел.", None,
         "НАФИ через Т—Ж", "https://t-j.ru/kto-ti-gamer/"),
        ("Играют больше 5 часов в неделю", 25.5e6, "чел.", None,
         "XYZ School через Т—Ж", "https://t-j.ru/kto-ti-gamer/"),
        ("Разработчиков разместили игры в VK Play", 2500, "чел./команд", 2023,
         "VK Play через StopGame", "https://stopgame.ru/newsdata/61101/vk_play_investiruet_120_mln_rubley_v_rossiyskie_igry"),
        ("Доля игр Steam 2025 с менее чем 10 отзывами", 9327 / 19112, "доля", 2025,
         "SteamDB через PC Gamer", "https://www.pcgamer.com/gaming-industry/more-than-19-000-games-launched-on-steam-this-year-but-almost-half-have-fewer-than-10-reviews"),
        ("МРОТ", 27093, "руб./мес.", 2026,
         "Минтруд", "https://buhexpert8.ru/?p=625083"),
        ("Медианная ожидаемая зарплата подростков 14–17 лет", 31400, "руб./мес.", 2025,
         "hh.ru через Sostav", "https://www.sostav.ru/publication/zarabotnaya-plata-na-kotoruyu-rasschityvayut-podrostki-75963.html"),
        ("Курс доллара ЦБ РФ", USD_RUB, "руб.", 2026,
         "ЦБ РФ через Myfin", "https://myfin.by/currency/cb-rf/02-11-2026"),
    ]
    df = pd.DataFrame(rows, columns=["indicator", "value", "unit", "year", "source", "url"])
    df["checked_date"] = CHECKED
    return df


def real_competitors() -> pd.DataFrame:
    rows = [
        ("PlaytestCloud", "выплата тестеру за 15 мин", 5, 9, "USD",
         "https://players.playtestcloud.com/article/118-how-much-money-will-i-earn"),
        ("PlaytestCloud", "подписка студии в месяц, от", 299, 299, "USD",
         "https://sourceforge.net/software/playtesting/saas/"),
        ("Game Tester", "цена за одного тестера, от", 8.5, 8.5, "USD",
         "https://sourceforge.net/software/playtesting/saas/"),
        ("Платформы удалённых тестов", "цена для студии за 15 мин, от", 39, 39, "USD",
         "https://gamesuserresearch.com/top-remote-playtest-platforms-for-unmoderated-testing/"),
        ("Классический плейтест AAA/AA", "затраты на тестера в час", 15, 30, "USD",
         "https://blog.webflow.xsolla.com/blog/improve-your-game-by-playtesting-in-the-cloud"),
    ]
    df = pd.DataFrame(rows, columns=["competitor", "item", "min", "max", "currency", "url"])
    df["min_rub"] = (df["min"] * USD_RUB).round()
    df["max_rub"] = (df["max"] * USD_RUB).round()
    df["checked_date"] = CHECKED
    return df


# ----------------------------------------------------------- синтетические опросы

def survey_developers(n: int = N_DEVELOPERS) -> pd.DataFrame:
    # Размер команды: большинство инди — одиночки и маленькие команды.
    team_size = rng.choice([1, 2, 3, 4, 5, 6, 8, 10, 15], size=n,
                           p=[0.34, 0.18, 0.14, 0.10, 0.08, 0.06, 0.04, 0.03, 0.03])
    team_type = np.where(team_size == 1, "Одиночка",
                         np.where(team_size <= 5, "Маленькая команда", "Студия"))

    # Бюджет игры: логнормально, медиана растёт с размером команды.
    # Ограничение сверху: почти все российские новинки дешевле $1 млн (АКИ).
    median_budget = np.select([team_size == 1, team_size <= 5],
                              [150_000, 1_000_000], 5_000_000)
    budget = rng.lognormal(np.log(median_budget), 0.8)
    budget = np.clip(budget, 10_000, 1_000_000 * USD_RUB).round(-3)

    platform = rng.choice(
        ["ПК (Steam)", "ПК (VK Play)", "Мобильные", "Веб (Яндекс Игры)", "Консоли"],
        size=n, p=[0.42, 0.14, 0.24, 0.16, 0.04])
    genre = rng.choice(GENRES, size=n, p=DEV_GENRE_P)
    stage = rng.choice(["Прототип", "Вертикальный срез", "Альфа", "Бета", "Релиз"],
                       size=n, p=[0.22, 0.18, 0.24, 0.24, 0.12])
    released_before = rng.random(n) < np.where(team_size == 1, 0.25, 0.5)

    method = rng.choice(
        ["Друзья и знакомые", "Discord/Telegram-сообщество", "Steam Playtest",
         "Не тестируют на внешних игроках", "Платный сервис"],
        size=n, p=[0.38, 0.24, 0.12, 0.22, 0.04])

    # Сколько внешних тестеров удалось найти на последний тест.
    base_found = {"Друзья и знакомые": 4, "Discord/Telegram-сообщество": 9,
                  "Steam Playtest": 25, "Не тестируют на внешних игроках": 0,
                  "Платный сервис": 15}
    testers_found = np.array([rng.poisson(base_found[m]) for m in method])

    # Удовлетворённость текущим тестированием (1–5): чем меньше нашли, тем ниже.
    satisfaction = np.clip(np.round(1.6 + 0.12 * np.minimum(testers_found, 20)
                                    + rng.normal(0, 0.7, n)), 1, 5).astype(int)

    # Сколько тестовых сессий в месяц нужно (по 30 минут).
    sessions_needed = np.clip(rng.poisson(np.where(team_size == 1, 6, 12)
                                          * np.where(np.isin(stage, ["Альфа", "Бета"]), 1.5, 1.0)),
                              0, None)

    # Готовность пользоваться сервисом: выше при низкой удовлетворённости.
    p_use = np.clip(0.75 - 0.12 * (satisfaction - 1) + rng.normal(0, 0.1, n), 0.02, 0.98)
    u = rng.random(n)
    would_use = np.select([u < p_use * 0.45, u < p_use, u < p_use + (1 - p_use) * 0.6],
                          ["Да", "Скорее да", "Скорее нет"], "Нет")

    # Максимальная цена за одну 30-минутную сессию тестера (руб.).
    # Медиана растёт с бюджетом; часть разработчиков платить не готова совсем.
    wtp = rng.lognormal(np.log(150 * (budget / 100_000) ** 0.35), 0.5)
    wtp = np.round(wtp / 10) * 10
    wont_pay = (rng.random(n) < 0.18) | (would_use == "Нет")
    wtp = np.where(wont_pay, 0, wtp)

    # Могут ли оплатить зарубежный сервис (карта, счёт за рубежом).
    can_pay_foreign = rng.random(n) < np.where(team_size >= 6, 0.35, 0.12)

    return pd.DataFrame({
        "dev_id": np.arange(1, n + 1),
        "team_size": team_size,
        "team_type": team_type,
        "budget_rub": budget.astype(int),
        "platform": platform,
        "genre": genre,
        "stage": stage,
        "released_before": released_before,
        "testing_method": method,
        "testers_found_last_test": testers_found,
        "testing_satisfaction_1_5": satisfaction,
        "sessions_needed_per_month": sessions_needed,
        "would_use_service": would_use,
        "max_price_per_session_rub": wtp.astype(int),
        "can_pay_foreign_service": can_pay_foreign,
    })


def survey_testers(n: int = N_TESTERS) -> pd.DataFrame:
    # Откликаются на подработку в основном молодые игроки: медиана ~23 года.
    age = np.clip(np.round(rng.gamma(2.0, 4.0, n) + 16), 16, 50).astype(int)
    occupation = np.where(
        age <= 22, rng.choice(["Студент", "Работает", "Школьник"], size=n, p=[0.72, 0.18, 0.10]),
        rng.choice(["Работает", "Студент", "Не работает"], size=n, p=[0.78, 0.12, 0.10]))
    occupation = np.where((occupation == "Школьник") & (age > 17), "Студент", occupation)
    gender = rng.choice(["М", "Ж"], size=n, p=[0.6, 0.4])
    city = rng.choice(["Москва/СПб", "Город-миллионник", "Другой город", "Село"],
                      size=n, p=[0.28, 0.27, 0.37, 0.08])

    hours_gaming = np.clip(rng.gamma(2.2, 5.0, n), 1, 60).round(1)
    platform = rng.choice(["ПК", "Мобильные", "ПК и мобильные", "Консоли"],
                          size=n, p=[0.40, 0.25, 0.28, 0.07])
    genre = rng.choice(GENRES, size=n, p=TESTER_GENRE_P)
    feedback_experience = rng.random(n) < 0.22
    wants_qa_career = rng.random(n) < np.where(occupation == "Студент", 0.28, 0.08)

    # Минимальная оплата за 30-минутную сессию, на которую человек согласен (руб.).
    # Ориентир: МРОТ ~27 тыс. руб./мес. (~165 руб./час); студенты и желающие
    # в QA соглашаются дешевле, работающие дороже.
    base = np.select([occupation == "Студент", occupation == "Школьник", occupation == "Работает"],
                     [180, 120, 320], 200)
    reservation = rng.lognormal(np.log(base), 0.45) * np.where(wants_qa_career, 0.7, 1.0)
    reservation = (np.round(reservation / 10) * 10).astype(int)

    free_if_interesting = rng.random(n) < np.where(hours_gaming > 15, 0.35, 0.18)
    sessions_per_month = np.clip(rng.poisson(1 + hours_gaming / 4), 0, 20)
    motivation = rng.choice(["Деньги", "Ранний доступ к играм", "Опыт для резюме",
                             "Влиять на игры", "Интерес"],
                            size=n, p=[0.42, 0.18, 0.14, 0.14, 0.12])
    motivation = np.where(wants_qa_career & (rng.random(n) < 0.5), "Опыт для резюме", motivation)
    payout_method = rng.choice(["СБП", "Карта РФ", "ЮMoney", "Не важно"],
                               size=n, p=[0.52, 0.30, 0.06, 0.12])

    return pd.DataFrame({
        "tester_id": np.arange(1, n + 1),
        "age": age,
        "gender": gender,
        "occupation": occupation,
        "city_type": city,
        "hours_gaming_per_week": hours_gaming,
        "platform": platform,
        "favorite_genre": genre,
        "has_feedback_experience": feedback_experience,
        "wants_qa_career": wants_qa_career,
        "min_pay_per_session_rub": reservation,
        "would_test_free_if_interesting": free_if_interesting,
        "sessions_per_month_willing": sessions_per_month,
        "main_motivation": motivation,
        "preferred_payout": payout_method,
    })


def main() -> None:
    OUT.mkdir(exist_ok=True)
    tables = {
        "real_steam_releases.csv": real_steam_releases(),
        "real_market_russia.csv": real_market_russia(),
        "real_competitors.csv": real_competitors(),
        "survey_developers.csv": survey_developers(),
        "survey_testers.csv": survey_testers(),
    }
    for name, df in tables.items():
        df.to_csv(OUT / name, index=False, encoding="utf-8-sig")
        print(f"{name}: {len(df)} строк")


if __name__ == "__main__":
    main()
