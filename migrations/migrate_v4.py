"""Add fasting history, preserving an independently restorable SQLite snapshot."""

from contextlib import closing
from itertools import zip_longest
import os
from pathlib import Path
import sqlite3
import tempfile


TABLE = """
CREATE TABLE IF NOT EXISTS fasting_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users (telegram_id),
    action TEXT NOT NULL,
    source TEXT NOT NULL,
    missed_before INTEGER NOT NULL,
    missed_after INTEGER NOT NULL,
    completed_before INTEGER NOT NULL,
    completed_after INTEGER NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""
INDEX = "CREATE INDEX IF NOT EXISTS idx_fasting_history_user_id ON fasting_history(user_id, id DESC)"


def _check(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise RuntimeError("SQLite integrity check failed")


def _schema_ready(db, schema):
    names = {name: sql for name, sql in db.execute(
        "SELECT name, sql FROM sqlite_master"
    )}
    for name, ddl in schema.items():
        if name in names:
            normalized = " ".join((names[name] or "").lower().split())
            expected = " ".join(ddl.replace("IF NOT EXISTS ", "").lower().split())
            if normalized != expected:
                raise RuntimeError(f"Unexpected schema for {name}")
    return schema.keys() <= names.keys()


def migrate_database(db_path: str) -> Path | None:
    return migrate_tables(db_path, "v4", {"fasting_history": TABLE, "idx_fasting_history_user_id": INDEX})


def migrate_tables(db_path: str, version: str, schema: dict[str, str], *, after_verify=None) -> Path | None:
    path = Path(db_path).resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("SELECT telegram_id, fasting_missed_days, fasting_completed_days FROM users LIMIT 0")
        if _schema_ready(db, schema):
            return None
        _check(db)
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + f".before-{version}-",
                                         suffix=".sqlite3", delete=False) as file:
            backup = Path(file.name)
        # A second reader can snapshot WAL while our transaction prevents other writers.
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as reader, \
                closing(sqlite3.connect(backup)) as copy:
            reader.backup(copy)
            _check(copy)
            for ddl in schema.values():
                db.execute(ddl)
            if not _schema_ready(db, schema):
                raise RuntimeError("Incomplete migration")
            for name, in copy.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                quoted = name.replace('"', '""')
                query = f'SELECT * FROM "{quoted}" ORDER BY rowid'
                if any(a != b for a, b in zip_longest(db.execute(query), copy.execute(query))):
                    raise RuntimeError(f"Data mismatch in {name}")
            if after_verify:
                after_verify(db)
            _check(db)
        return backup


if __name__ == "__main__":
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith("sqlite:///"):
        raise SystemExit("Set DATABASE_URL to an existing SQLite file")
    backup = migrate_database(url.removeprefix("sqlite:///"))
    print(f"v4 OK. Backup: {backup}" if backup else "v4 already installed")
