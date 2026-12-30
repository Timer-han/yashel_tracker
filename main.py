import asyncio
from pathlib import Path
from migrations import migrate_v4, migrate_v5
import logging
import uvicorn
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage, SimpleEventIsolation

from app.core.config import config
from app.core.database.connection import db_manager
from app.bot.handlers import register_all_handlers
from app.tasks.scheduler import start_scheduler
from app.api import create_api_app
from app import __version__, __author__

# Настройка логирования
logging.basicConfig(
    level=logging.INFO if config.DEBUG else logging.WARNING,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def main():
    """Главная функция"""
    logger.info(f"🚀 Запуск Яшел Трекер v{__version__} (автор: {__author__})...")

    # logger.info("🚀 Запуск Яшел Трекер...")
    
    if config.WEB_APP_URL.startswith("https://") and not config.DEBUG and len(config.SESSION_SECRET_KEY) < 32:
        raise ValueError("Для публичного сайта требуется SESSION_SECRET_KEY длиной не менее 32 символов")

    # Инициализация базы данных
    path = Path(db_manager.db_path)
    if path.is_file() and path.stat().st_size:
        for migration in (migrate_v4, migrate_v5):
            backup = await asyncio.to_thread(migration.migrate_database, str(path))
            if backup:
                logger.warning("Миграция SQLite завершена. Резервная копия %s", backup)
    await db_manager.initialize_database()
    
    # Создание бота и диспетчера
    bot = Bot(token=config.BOT_TOKEN)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage, events_isolation=SimpleEventIsolation())
    
    # Регистрация обработчиков
    register_all_handlers(dp)
    
    # Запуск планировщика задач
    start_scheduler()

    # Веб-API работает в том же процессе и том же event loop, что и бот —
    # это позволяет им безопасно делить один файл SQLite без межпроцессных блокировок.
    api_app = create_api_app(bot=bot)
    server = uvicorn.Server(
        uvicorn.Config(
            api_app,
            host="0.0.0.0",
            port=config.API_PORT,
            log_level="info" if config.DEBUG else "warning",
        )
    )

    try:
        logger.info(f"✅ Бот и API запущены и готовы к работе (порт API: {config.API_PORT})")
        await asyncio.gather(
            dp.start_polling(bot),
            server.serve(),
        )
    except KeyboardInterrupt:
        logger.info("🛑 Получен сигнал остановки")
    finally:
        await bot.session.close()
        logger.info("👋 Бот остановлен")

if __name__ == "__main__":
    asyncio.run(main())
