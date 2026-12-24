import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from jinja2 import Environment, FileSystemLoader

root = Path(__file__).parent
templates = Environment(loader=FileSystemLoader(root), autoescape=True)


@contextmanager
def database():
    db = sqlite3.connect(os.getenv("DB_PATH", root / "play.db"))
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


with database() as db:
    db.executescript((root / "schema.sql").read_text(encoding="utf8"))
    # Сохранить игры из первоначальной версии демо.
    columns = {row["name"] for row in db.execute("PRAGMA table_info(games)")}
    if "paused" not in columns:
        db.execute(
            "ALTER TABLE games ADD COLUMN paused INTEGER NOT NULL DEFAULT 0 CHECK(paused IN (0,1))"
        )
