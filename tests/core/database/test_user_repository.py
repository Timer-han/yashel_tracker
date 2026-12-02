from app.core.database.connection import db_manager
from app.core.database.models.user import User
from app.core.database.repositories.user_repository import UserRepository


async def test_create_and_fetch_user_round_trips_language_code(temp_db):
    await db_manager.initialize_database()
    repo = UserRepository()

    await repo.create_user(User(telegram_id=100, username="aysha", language_code="tt"))

    fetched = await repo.get_user_by_telegram_id(100)
    assert fetched is not None
    assert fetched.language_code == "tt"


async def test_create_user_defaults_language_code_to_ru(temp_db):
    await db_manager.initialize_database()
    repo = UserRepository()

    await repo.create_user(User(telegram_id=101, username="ivan"))

    fetched = await repo.get_user_by_telegram_id(101)
    assert fetched.language_code == "ru"
