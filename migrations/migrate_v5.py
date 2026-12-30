"""Calendar dates are explicit. Never infer past fasting dates from entry timestamps."""
import os

from migrations.migrate_v4 import migrate_tables

SCHEMA = {
    "calendar_entries": """
CREATE TABLE IF NOT EXISTS calendar_entries (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (telegram_id),
    day TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN (
        'regular','recorded','observed','counted','missed','kaffarat','skip'
    )),
    UNIQUE (user_id, day)
)
""",
    "kaffarats": """
CREATE TABLE IF NOT EXISTS kaffarats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users (telegram_id),
    number INTEGER NOT NULL CHECK (number > 0),
    title TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    archived_at DATETIME,
    UNIQUE (user_id, number)
)
""",
    "kaffarat_attempts": """
CREATE TABLE IF NOT EXISTS kaffarat_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kaffarat_id INTEGER NOT NULL REFERENCES kaffarats (id) ON DELETE CASCADE,
    start_day TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (kaffarat_id, start_day)
)
""",
    "kaffarat_days": """
CREATE TABLE IF NOT EXISTS kaffarat_days (
    entry_id INTEGER PRIMARY KEY REFERENCES calendar_entries (id) ON DELETE CASCADE,
    attempt_id INTEGER NOT NULL REFERENCES kaffarat_attempts (id) ON DELETE CASCADE
)
""",
    "idx_kaffarat_attempt": """
CREATE INDEX IF NOT EXISTS idx_kaffarat_attempt ON kaffarat_days (attempt_id)
""",
}

for operation in ("INSERT", "UPDATE"):
    name = "check_kaffarat_" + operation.lower()
    SCHEMA[name] = f"""
CREATE TRIGGER IF NOT EXISTS {name} BEFORE {operation} ON kaffarat_days
WHEN NOT EXISTS (
    SELECT 1 FROM calendar_entries e
    JOIN kaffarats k ON k.user_id = e.user_id
    JOIN kaffarat_attempts a ON a.kaffarat_id = k.id
    WHERE e.id = NEW.entry_id AND a.id = NEW.attempt_id AND e.kind IN ('kaffarat','skip')
)
BEGIN SELECT RAISE(ABORT, 'Invalid kaffarat owner or day'); END
"""


def _merge_draft_tables(db):
    """Import local previews. A duplicate date fails the transaction."""
    for name, field in (("fasting_days", "kind"), ("ramadan_days", "status"), ("calendar_days", "kind")):
        columns = [row[1] for row in db.execute(f"PRAGMA table_info({name})")]
        if not columns:
            continue
        if columns != ["user_id", "day", field]:
            raise RuntimeError(f"Unexpected columns in {name}")
        source = f"SELECT user_id, day, {field} FROM {name}"
        db.execute(f"INSERT INTO calendar_entries(user_id,day,kind) {source}")
        if db.execute(f"{source} EXCEPT SELECT user_id, day, kind FROM calendar_entries").fetchone():
            raise RuntimeError(f"Incomplete import of {name}")
        db.execute(f"DROP TABLE {name}")

    columns = [r[1] for r in db.execute("PRAGMA table_info(kaffarat_plans)")]
    if columns:
        if columns != ["user_id", "start_day"]:
            raise RuntimeError("Unexpected kaffarat_plans schema")
        db.execute("INSERT INTO kaffarats(user_id,number) SELECT user_id,1 FROM kaffarat_plans")
        db.execute("""INSERT INTO kaffarat_attempts(kaffarat_id,start_day)
                      SELECT k.id,p.start_day FROM kaffarat_plans p JOIN kaffarats k USING(user_id)""")
        # No reliable owner for marks before the last known start. Keep them unassigned.
        db.execute("""INSERT INTO kaffarat_days(entry_id,attempt_id)
                      SELECT e.id,a.id FROM calendar_entries e JOIN kaffarats k USING(user_id)
                      JOIN kaffarat_attempts a ON a.kaffarat_id=k.id
                      WHERE e.kind IN ('kaffarat','skip') AND e.day >= a.start_day""")
        db.execute("DROP TABLE kaffarat_plans")
    for table in ("calendar_entries", "kaffarats", "kaffarat_attempts", "kaffarat_days"):
        if db.execute(f"PRAGMA foreign_key_check({table})").fetchone():
            raise RuntimeError(f"Invalid reference in {table}")


def migrate_database(db_path: str):
    return migrate_tables(db_path, "v5", SCHEMA, after_verify=_merge_draft_tables)


if __name__ == "__main__":
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith("sqlite:///"):
        raise SystemExit("Set DATABASE_URL to an existing SQLite file")
    backup = migrate_database(url.removeprefix("sqlite:///"))
    print(f"v5 OK. Backup: {backup}" if backup else "v5 already installed")
