from unittest.mock import AsyncMock, MagicMock

from aiogram.enums import ChatType

from app.bot.handlers.common.start import cmd_start
from app.core.config import config
from app.core.database.connection import db_manager
from app.core.services.user_service import UserService


def make_message(telegram_id: int, language_code: str = "ru", username: str = None) -> MagicMock:
    message = MagicMock()
    message.from_user.id = telegram_id
    message.from_user.username = username
    message.from_user.language_code = language_code
    message.answer = AsyncMock()
    return message


def make_state() -> MagicMock:
    state = MagicMock()
    state.clear = AsyncMock()
    state.set_state = AsyncMock()
    return state


async def test_new_user_gets_localized_welcome_in_their_telegram_language(temp_db):
    await db_manager.initialize_database()
    message = make_message(500, language_code="en-US")
    state = make_state()

    await cmd_start(message, state)

    message.answer.assert_awaited_once()
    sent_text = message.answer.call_args.args[0]
    assert sent_text.startswith("Peace be upon you!")


async def test_registered_user_sees_menu_title_in_their_language(temp_db):
    await db_manager.initialize_database()
    await UserService().get_or_create_user(telegram_id=501, telegram_language_code="en")
    await UserService().complete_registration(telegram_id=501, gender="male")
    message = make_message(501, language_code="en")
    state = make_state()

    await cmd_start(message, state)

    sent_text = message.answer.call_args.args[0]
    assert "Main menu" in sent_text
    assert "Peace be upon you, brother!" in sent_text


async def test_registered_user_with_username_is_greeted_by_username(temp_db):
    await db_manager.initialize_database()
    await UserService().get_or_create_user(telegram_id=502, username="aysha", telegram_language_code="ru")
    await UserService().complete_registration(telegram_id=502, gender="female")
    message = make_message(502, username="aysha")
    state = make_state()

    await cmd_start(message, state)

    sent_text = message.answer.call_args.args[0]
    assert "aysha" in sent_text


async def test_start_links_to_the_website_in_a_private_chat(temp_db, monkeypatch):
    await db_manager.initialize_database()
    monkeypatch.setattr(config, "WEB_APP_URL", "https://yashel-tracker.ru")
    message = make_message(503)
    message.chat.type = ChatType.PRIVATE

    await cmd_start(message, make_state())

    assert message.answer.await_count == 2
    button = message.answer.call_args.kwargs["reply_markup"].inline_keyboard[0][0]
    assert button.text == "Открыть сайт"
    assert button.web_app.url == "https://yashel-tracker.ru"
