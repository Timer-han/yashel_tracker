from app.core.database.connection import db_manager
from app.core.services.user_service import UserService


async def test_get_or_create_user_sets_language_from_telegram_on_first_contact(temp_db):
    await db_manager.initialize_database()
    service = UserService()

    user = await service.get_or_create_user(
        telegram_id=300, username="ali", telegram_language_code="tt-RU"
    )

    assert user.language_code == "tt"


async def test_get_or_create_user_defaults_to_ru_for_unsupported_telegram_language(temp_db):
    await db_manager.initialize_database()
    service = UserService()

    user = await service.get_or_create_user(
        telegram_id=301, username="hans", telegram_language_code="de-DE"
    )

    assert user.language_code == "ru"


async def test_get_or_create_user_does_not_overwrite_language_on_repeat_contact(temp_db):
    await db_manager.initialize_database()
    service = UserService()

    await service.get_or_create_user(telegram_id=302, telegram_language_code="en-US")
    await service.set_language(telegram_id=302, language_code="tt")

    # A later /start (which always passes the *current* Telegram client language)
    # must not silently revert the user's manual choice.
    again = await service.get_or_create_user(telegram_id=302, telegram_language_code="en-US")

    assert again.language_code == "tt"


async def test_set_language_persists(temp_db):
    await db_manager.initialize_database()
    service = UserService()
    await service.get_or_create_user(telegram_id=303)

    await service.set_language(telegram_id=303, language_code="en")

    updated = await service.user_repo.get_user_by_telegram_id(303)
    assert updated.language_code == "en"
