from contextlib import closing
import sqlite3

import pytest

from migrations.migrate_v4 import migrate_database


def test_v4_preserves_wal_and_history(tmp_path):
    path = tmp_path / "tracker.db"
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE users(telegram_id INTEGER UNIQUE, fasting_missed_days, fasting_completed_days)")
        db.execute("INSERT INTO users VALUES (1, 7, 3)")
        db.commit()
        backup = migrate_database(str(path))
        with closing(sqlite3.connect(backup)) as old:
            assert old.execute("SELECT * FROM users").fetchall() == [(1, 7, 3)]
            assert not old.execute("PRAGMA table_info(fasting_history)").fetchall()
        assert db.execute("SELECT * FROM users").fetchall() == [(1, 7, 3)]
        assert db.execute("SELECT count(*) FROM fasting_history").fetchone() == (0,)
        assert migrate_database(str(path)) is None
        db.execute("DROP INDEX idx_fasting_history_user_id")
        db.execute("CREATE INDEX idx_fasting_history_user_id ON fasting_history(id)")
        with pytest.raises(RuntimeError, match="Unexpected schema"):
            migrate_database(str(path))


def test_v4_fails_on_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        migrate_database(str(tmp_path / "absent.db"))


def test_v4_rolls_back_if_verification_fails(tmp_path, monkeypatch):
    from migrations import migrate_v4
    path = tmp_path / "old.db"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE users(telegram_id INTEGER UNIQUE, fasting_missed_days, fasting_completed_days)")
        db.execute("INSERT INTO users VALUES (1, 7, 3)")
        db.commit()

    def fail_after_ddl(db):
        if db.execute("PRAGMA table_info(fasting_history)").fetchall():
            raise RuntimeError("verification failed")

    monkeypatch.setattr(migrate_v4, "_check", fail_after_ddl)
    with pytest.raises(RuntimeError, match="verification failed"):
        migrate_database(str(path))
    with closing(sqlite3.connect(path)) as db:
        assert not db.execute("PRAGMA table_info(fasting_history)").fetchall()
        assert db.execute("SELECT * FROM users").fetchall() == [(1, 7, 3)]
