import aiosqlite

from migrations.migrate_v3 import backup_database, migrate_database


async def create_legacy_schema(db_path: str):
    """Mimics the schema as it existed right after migrate_v2 -- no language_code, no web_login_codes."""
    connection = await aiosqlite.connect(db_path)
    try:
        await connection.execute("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                gender TEXT,
                role TEXT DEFAULT 'user',
                is_registered BOOLEAN DEFAULT FALSE,
                daily_notifications_enabled INTEGER DEFAULT 1
            )
        """)
        await connection.execute(
            "INSERT INTO users (telegram_id, username) VALUES (42, 'existing_user')"
        )
        await connection.commit()
    finally:
        await connection.close()


async def test_migrate_v3_adds_language_code_column(temp_db):
    await create_legacy_schema(temp_db)

    await migrate_database(temp_db)

    connection = await aiosqlite.connect(temp_db)
    try:
        cursor = await connection.execute("PRAGMA table_info(users)")
        columns = [row[1] for row in await cursor.fetchall()]
        assert "language_code" in columns

        # Existing rows survive the migration untouched.
        cursor = await connection.execute(
            "SELECT telegram_id, username FROM users WHERE telegram_id = 42"
        )
        row = await cursor.fetchone()
        assert row == (42, 'existing_user')
    finally:
        await connection.close()


async def test_migrate_v3_creates_web_login_codes_table(temp_db):
    await create_legacy_schema(temp_db)

    await migrate_database(temp_db)

    connection = await aiosqlite.connect(temp_db)
    try:
        cursor = await connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='web_login_codes'"
        )
        assert await cursor.fetchone() is not None
    finally:
        await connection.close()


async def test_migrate_v3_is_idempotent(temp_db):
    await create_legacy_schema(temp_db)

    await migrate_database(temp_db)
    await migrate_database(temp_db)  # must not raise the second time

    connection = await aiosqlite.connect(temp_db)
    try:
        cursor = await connection.execute("PRAGMA table_info(users)")
        columns = [row[1] for row in await cursor.fetchall()]
        assert columns.count("language_code") == 1
    finally:
        await connection.close()



async def test_backup_copies_committed_wal_data(temp_db):
    async with aiosqlite.connect(temp_db) as source:
        await source.execute("PRAGMA journal_mode=WAL")
        await source.execute("PRAGMA wal_autocheckpoint=0")
        await source.execute("CREATE TABLE sample (payload BLOB NOT NULL)")
        await source.execute("INSERT INTO sample VALUES (zeroblob(1048576))")
        await source.commit()

        backup_path = await backup_database(temp_db)
        async with aiosqlite.connect(backup_path) as snapshot:
            async with snapshot.execute("SELECT length(payload) FROM sample") as cursor:
                assert await cursor.fetchone() == (1048576,)
            async with snapshot.execute("PRAGMA integrity_check") as cursor:
                assert await cursor.fetchall() == [("ok",)]
