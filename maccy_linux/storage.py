"""SQLite persistence for history items and their clipboard contents."""
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT '',
    first_copied_at REAL NOT NULL,
    last_copied_at REAL NOT NULL,
    number_of_copies INTEGER NOT NULL DEFAULT 1,
    pin TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS contents (
    item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    type TEXT NOT NULL,
    value BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS contents_item ON contents(item_id);
"""

TEXT_TYPE = "text/plain;charset=utf-8"
HTML_TYPE = "text/html"
RTF_TYPE = "text/rtf"
PNG_TYPE = "image/png"
URI_LIST_TYPE = "text/uri-list"
IMAGE_TYPES = (PNG_TYPE,)
TEXT_TYPES = (TEXT_TYPE, HTML_TYPE, RTF_TYPE)
FILE_TYPES = (URI_LIST_TYPE,)


@dataclass(eq=False)
class HistoryItem:
    contents: dict = field(default_factory=dict)  # mime type -> bytes
    title: str = ""
    first_copied_at: float = field(default_factory=time.time)
    last_copied_at: float = field(default_factory=time.time)
    number_of_copies: int = 1
    pin: str | None = None
    id: int | None = None

    @property
    def text(self) -> str | None:
        value = self.contents.get(TEXT_TYPE)
        return value.decode("utf-8", "replace") if value is not None else None

    @property
    def image(self) -> bytes | None:
        return self.contents.get(PNG_TYPE)

    @property
    def file_uris(self) -> list[str]:
        value = self.contents.get(URI_LIST_TYPE)
        if not value:
            return []
        lines = value.decode("utf-8", "replace").splitlines()
        return [line for line in lines if line and not line.startswith("#")]

    def supersedes(self, other: "HistoryItem") -> bool:
        """Same rule as Maccy: every content of `other` is also in self."""
        return bool(other.contents) and all(
            self.contents.get(kind) == value for kind, value in other.contents.items()
        )

    def generate_title(self) -> str:
        if self.image is not None and self.text is None:
            return ""
        uris = self.file_uris
        if uris and self.text is None:
            from urllib.parse import unquote, urlparse
            return "\n".join(unquote(urlparse(u).path) or u for u in uris)
        return self.text or ""


class Storage:
    def __init__(self, path: Path | str | None = None):
        if path is None:
            from .paths import data_dir
            path = data_dir() / "history.db"
        self.db = sqlite3.connect(str(path))
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA journal_mode = WAL")
        self.db.executescript(SCHEMA)
        self.db.commit()

    def load(self) -> list[HistoryItem]:
        items = {}
        for row in self.db.execute(
            "SELECT id, title, first_copied_at, last_copied_at, number_of_copies, pin FROM items"
        ):
            items[row[0]] = HistoryItem(
                id=row[0], title=row[1], first_copied_at=row[2],
                last_copied_at=row[3], number_of_copies=row[4], pin=row[5],
            )
        for item_id, kind, value in self.db.execute("SELECT item_id, type, value FROM contents"):
            if item_id in items:
                items[item_id].contents[kind] = bytes(value)
        return list(items.values())

    def insert(self, item: HistoryItem):
        cur = self.db.execute(
            "INSERT INTO items (title, first_copied_at, last_copied_at, number_of_copies, pin)"
            " VALUES (?, ?, ?, ?, ?)",
            (item.title, item.first_copied_at, item.last_copied_at, item.number_of_copies, item.pin),
        )
        item.id = cur.lastrowid
        self.db.executemany(
            "INSERT INTO contents (item_id, type, value) VALUES (?, ?, ?)",
            [(item.id, k, sqlite3.Binary(v)) for k, v in item.contents.items()],
        )
        self.db.commit()

    def update(self, item: HistoryItem):
        if item.id is None:
            return
        self.db.execute(
            "UPDATE items SET title=?, first_copied_at=?, last_copied_at=?, number_of_copies=?, pin=?"
            " WHERE id=?",
            (item.title, item.first_copied_at, item.last_copied_at, item.number_of_copies,
             item.pin, item.id),
        )
        self.db.commit()

    def delete(self, items):
        ids = [(i.id,) for i in items if i.id is not None]
        self.db.executemany("DELETE FROM items WHERE id=?", ids)
        self.db.commit()

    def close(self):
        self.db.close()
