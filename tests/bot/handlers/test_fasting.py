from unittest.mock import AsyncMock, MagicMock

from app.bot.handlers.user.fasting import router
from app.core.database.connection import db_manager
from app.core.database.repositories.user_repository import UserRepository
from app.core.services.user_service import UserService


async def test_quick_fasting_buttons_update_the_counter_and_return_to_menu(temp_db):
    await db_manager.initialize_database()
    await UserService().get_or_create_user(telegram_id=820001)
    await UserService().complete_registration(telegram_id=820001, gender="male")

    callback = MagicMock(data="fast_adjust_missed_3", answer=AsyncMock())
    callback.from_user.id = 820001
    callback.message.answer = AsyncMock()
    callback.message.edit_text = AsyncMock()
    await router.callback_query.trigger(callback)

    user = await UserRepository().get_user_by_telegram_id(820001)
    assert user.fasting_missed_days == 3

    callback.data = "fast_done"
    callback.message.edit_text.reset_mock()
    await router.callback_query.trigger(callback)
    callback.message.edit_text.assert_awaited_once()
    assert "Пропущено дней: *3*" in callback.message.edit_text.call_args.args[0]
