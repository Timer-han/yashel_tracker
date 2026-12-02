import aiosqlite

from app.core.database.connection import db_manager


async def test_initialize_database_creates_language_code_with_default(temp_db):
    await db_manager.initialize_database()

    connection = await aiosqlite.connect(temp_db)
    try:
        cursor = await connection.execute("PRAGMA table_info(users)")
        columns = {row[1]: row for row in await cursor.fetchall()}
        assert "language_code" in columns
        assert columns["language_code"][4] == "'ru'"  # default value, as stored by sqlite
    finally:
        await connection.close()


async def test_initialize_database_creates_web_login_codes_table(temp_db):
    await db_manager.initialize_database()

    connection = await aiosqlite.connect(temp_db)
    try:
        cursor = await connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='web_login_codes'"
        )
        assert await cursor.fetchone() is not None
    finally:
        await connection.close()


async def test_initialize_database_enables_wal_mode(temp_db):
    await db_manager.initialize_database()

    connection = await aiosqlite.connect(temp_db)
    try:
        cursor = await connection.execute("PRAGMA journal_mode")
        row = await cursor.fetchone()
        assert row[0].lower() == "wal"
    finally:
        await connection.close()


async def test_initialize_database_is_idempotent(temp_db):
    await db_manager.initialize_database()
    await db_manager.initialize_database()  # must not raise on re-run
