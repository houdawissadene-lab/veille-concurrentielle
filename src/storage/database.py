"""Couche 2 - Data Storage : données brutes et données traitées (SQLite)."""
import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

from src.common.models import CleanDocument, RawDocument

DB_PATH = Path("data/local/veille.db")
TABLES = ("raw", "clean")


class Storage:
    def __init__(self, path=DB_PATH):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        for table in TABLES:
            self.db.execute(f"CREATE TABLE IF NOT EXISTS {table} (url TEXT PRIMARY KEY, data TEXT)")

    def _save(self, table, docs):
        with self.db:
            self.db.executemany(
                f"INSERT OR REPLACE INTO {table} VALUES (?, ?)",
                [(d.url, json.dumps(asdict(d), ensure_ascii=False)) for d in docs],
            )

    def _load(self, table, cls):
        return [cls(**json.loads(row[0])) for row in self.db.execute(f"SELECT data FROM {table}")]

    def save_raw(self, docs: list[RawDocument]):
        self._save("raw", docs)

    def load_raw(self) -> list[RawDocument]:
        return self._load("raw", RawDocument)

    def save_clean(self, docs: list[CleanDocument]):
        self._save("clean", docs)

    def load_clean(self) -> list[CleanDocument]:
        return self._load("clean", CleanDocument)

    def close(self):
        self.db.close()
