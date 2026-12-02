from unittest.mock import AsyncMock, MagicMock

from app.bot.handlers.user.language import cmd_language, process_language_change
from app.core.database.connection import db_manager
from app.core.services.user_service import UserService


def make_message(telegram_id: int) -> MagicMock:
    message = MagicMock()
    message.from_user.id = telegram_id
    message.from_user.username = None
    message.from_user.language_code = "ru"
    message.answer = AsyncMock()
    return message


def make_callback(telegram_id: int, lang: str) -> MagicMock:
    callback = MagicMock()
    callback.from_user.id = telegram_id
    callback.data = f"set_language_{lang}"
    callback.message.edit_text = AsyncMock()
    callback.answer = AsyncMock()
    return callback


async def test_cmd_language_sends_prompt_in_current_language(temp_db):
    await db_manager.initialize_database()
    await UserService().get_or_create_user(telegram_id=400)
    message = make_message(400)

    await cmd_language(message)

    message.answer.assert_awaited_once()
    sent_text = message.answer.call_args.args[0]
    assert "язык" in sent_text.lower()


async def test_process_language_change_persists_and_confirms(temp_db):
    await db_manager.initialize_database()
    await UserService().get_or_create_user(telegram_id=401)
    callback = make_callback(401, "en")

    await process_language_change(callback)

    updated = await UserService().user_repo.get_user_by_telegram_id(401)
    assert updated.language_code == "en"
    callback.message.edit_text.assert_awaited_once()
    assert "English" in callback.message.edit_text.call_args.args[0]
    callback.answer.assert_awaited_once()


async def test_process_language_change_ignores_unsupported_language(temp_db):
    await db_manager.initialize_database()
    await UserService().get_or_create_user(telegram_id=402)
    callback = make_callback(402, "fr")

    await process_language_change(callback)

    updated = await UserService().user_repo.get_user_by_telegram_id(402)
    assert updated.language_code == "ru"  # unchanged
    callback.message.edit_text.assert_not_awaited()
