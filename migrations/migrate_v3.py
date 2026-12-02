import asyncio
from contextlib import closing
from datetime import datetime
import logging
import os
from pathlib import Path
import sqlite3
import tempfile
import time

import aiosqlite

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def backup_database(db_path: str):
    """Создание резервной копии базы данных"""
    if not os.path.exists(db_path):
        logger.info(f"База данных {db_path} не существует, создание новой...")
        return None

    path = Path(db_path).resolve()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f"{path.name}.backup_{timestamp}_", delete=False) as backup:
        backup_path = backup.name

    try:
        await asyncio.to_thread(_copy_database, path, backup_path)
    except Exception:
        Path(backup_path).unlink(missing_ok=True)
        raise

    logger.info("Создана резервная копия: %s", backup_path)
    return backup_path


def _copy_database(path: Path, backup_path: str) -> None:
    deadline = time.monotonic() + 30

    def check_deadline(_status: int, _remaining: int, _total: int) -> None:
        if time.monotonic() >= deadline:
            raise TimeoutError("Не удалось завершить копирование SQLite за 30 секунд")

    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(backup_path)) as destination:
            source.backup(destination, pages=128, progress=check_deadline, sleep=0.1)


async def check_table_structure(connection: aiosqlite.Connection):
    """Проверка текущей структуры таблицы users"""
    cursor = await connection.execute("PRAGMA table_info(users)")
    columns = await cursor.fetchall()
    column_names = [col[1] for col in columns]
    logger.info(f"Текущие столбцы в таблице users: {column_names}")
    return column_names


async def table_exists(connection: aiosqlite.Connection, table_name: str) -> bool:
    cursor = await connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
    )
    return await cursor.fetchone() is not None


async def migrate_database(db_path: str):
    """Миграция v3: язык интерфейса (бот+сайт) и одноразовые коды для входа на сайт.

    Полностью additive и идемпотентна (IF NOT EXISTS / guarded ALTER) -- в отличие
    от migrate_v2.py здесь нет пересоздания существующих таблиц, поэтому миграцию
    безопасно повторно запускать и легко откатить (новые столбец/таблица просто
    останутся неиспользуемыми).
    """

    await backup_database(db_path)

    connection = await aiosqlite.connect(db_path)
    connection.row_factory = aiosqlite.Row

    try:
        current_columns = await check_table_structure(connection)

        # WAL-режим снижает SQLITE_BUSY при конкурентных корутинах бота и API
        # в едином процессе (см. docs/website-plan-ru.md). SQLite не позволяет
        # переключать journal_mode внутри открытой транзакции, поэтому это
        # делается до BEGIN TRANSACTION.
        await connection.execute("PRAGMA journal_mode=WAL")

        await connection.execute("BEGIN TRANSACTION")

        # 1. Язык интерфейса пользователя (ru/tt/en) -- общий и для бота, и для сайта.
        if "language_code" not in current_columns:
            logger.info("Добавление столбца language_code в таблицу users...")
            await connection.execute(
                "ALTER TABLE users ADD COLUMN language_code TEXT DEFAULT 'ru'"
            )
        else:
            logger.info("Столбец language_code уже существует, пропускаем.")

        # 2. Одноразовые коды для входа на сайт через бота (запасной способ авторизации).
        if not await table_exists(connection, "web_login_codes"):
            logger.info("Создание таблицы web_login_codes...")
        await connection.execute("""
            CREATE TABLE IF NOT EXISTS web_login_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                code TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                expires_at DATETIME NOT NULL,
                used_at DATETIME DEFAULT NULL,
                FOREIGN KEY (telegram_id) REFERENCES users (telegram_id)
            )
        """)
        await connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_web_login_codes_code ON web_login_codes(code)
        """)
        await connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_web_login_codes_telegram_id ON web_login_codes(telegram_id)
        """)

        await connection.commit()
        logger.info("Миграция v3 успешно завершена!")

        new_columns = await check_table_structure(connection)
        logger.info(f"Структура таблицы users после миграции: {new_columns}")

    except Exception as e:
        await connection.rollback()
        logger.error(f"Ошибка миграции: {e}")
        raise
    finally:
        await connection.close()


async def main():
    """Главная функция"""
    database_url = os.getenv("DATABASE_URL", "sqlite:///data/yashel_tracker.db")
    if not database_url.startswith("sqlite:///"):
        raise ValueError("DATABASE_URL должен указывать на файл SQLite")
    db_path = database_url.removeprefix("sqlite:///")
    if not Path(db_path).is_file():
        raise FileNotFoundError(db_path)

    await migrate_database(db_path)
    logger.info("Процесс миграции завершен!")


if __name__ == "__main__":
    asyncio.run(main())
