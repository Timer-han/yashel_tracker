from contextlib import closing
import sqlite3

from migrations.migrate_v5 import migrate_database


def test_v5_backup_keeps_old_totals_undated(tmp_path):
    path = tmp_path / "tracker.db"
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE users(telegram_id INTEGER UNIQUE, fasting_missed_days, fasting_completed_days)")
        db.execute("INSERT INTO users VALUES (1, 10, 4)")
        db.commit()
        backup = migrate_database(str(path))
        with closing(sqlite3.connect(backup)) as copy:
            assert copy.execute("SELECT * FROM users").fetchall() == [(1, 10, 4)]
            assert not copy.execute("PRAGMA table_info(calendar_entries)").fetchall()
        assert db.execute("SELECT * FROM users").fetchall() == [(1, 10, 4)]
        assert db.execute("SELECT count(*) FROM calendar_entries").fetchone() == (0,)
        assert migrate_database(str(path)) is None


def test_merge_preview_and_rollback_on_collision(tmp_path):
    import pytest
    path = tmp_path / "draft.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE users(telegram_id INTEGER UNIQUE, fasting_missed_days, fasting_completed_days);
            INSERT INTO users VALUES (1, 2, 1);
            CREATE TABLE fasting_days(user_id, day, kind);
            CREATE TABLE ramadan_days(user_id, day, status);
            INSERT INTO fasting_days VALUES(1, '2026-03-14','regular');
            INSERT INTO ramadan_days VALUES(1, '2026-03-14','counted');
        """)
        with pytest.raises(sqlite3.IntegrityError):
            migrate_database(str(path))
        assert not db.execute("PRAGMA table_info(calendar_entries)").fetchall()
        assert db.execute("SELECT count(*) FROM fasting_days").fetchone() == (1,)
        db.execute("UPDATE ramadan_days SET day='2026-03-15'")
        db.commit()
        backup = migrate_database(str(path))
        assert db.execute("SELECT kind FROM calendar_entries ORDER BY day").fetchall() == [('regular',), ('counted',)]
        with closing(sqlite3.connect(backup)) as before:
            assert before.execute("SELECT status FROM ramadan_days").fetchone() == ('counted',)
        assert migrate_database(str(path)) is None


def test_migrate_single_plan_preserves_unassigned_days_and_owner(tmp_path):
    import pytest
    path = tmp_path / "draft.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE users(telegram_id INTEGER UNIQUE, fasting_missed_days, fasting_completed_days);
            INSERT INTO users VALUES (1, 4, 3), (2, 0, 0);
            CREATE TABLE calendar_days(user_id, day, kind);
            CREATE TABLE kaffarat_plans(user_id PRIMARY KEY, start_day);
            INSERT INTO kaffarat_plans VALUES (1,'2026-01-02'),(2,'2026-01-02');
            INSERT INTO calendar_days VALUES (1,'2026-01-01','kaffarat'),(1,'2026-01-02','kaffarat'),
               (1,'2026-01-03','skip'), (1,'2026-01-04','regular'), (2,'2026-01-02','kaffarat');
        """)
        backup = migrate_database(str(path))
        assert backup and migrate_database(str(path)) is None
        assert db.execute('SELECT count(*) FROM calendar_entries').fetchone()[0] == 5
        assert db.execute('SELECT count(*) FROM kaffarat_days').fetchone()[0] == 3
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []
        with pytest.raises(sqlite3.IntegrityError, match="owner"):
            db.execute("""INSERT INTO kaffarat_days SELECT e.id,a.id FROM calendar_entries e,
                kaffarat_attempts a JOIN kaffarats k ON k.id=a.kaffarat_id
                WHERE e.day='2026-01-01' AND k.user_id=2""")
