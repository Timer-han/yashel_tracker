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


async def _fasting_button(button, user_id=820001, chat_type="private"):
    callback = MagicMock(data=button, answer=AsyncMock())
    callback.from_user.id = user_id
    callback.message.chat.type = chat_type
    callback.message.answer = AsyncMock()
    callback.message.edit_text = AsyncMock()
    await router.callback_query.trigger(callback)
    callback.message.ack = callback.answer
    return callback.message


async def test_fasting_receipt_shows_change_then_only_buttons_and_no_false_congratulations(temp_db):
    from app.core.database.repositories.fasting_repository import FastingRepository

    await db_manager.initialize_database()
    await UserService().get_or_create_user(820001)
    await UserService().complete_registration(820001)
    message = await _fasting_button("fast_completed")
    assert "нечего" in message.ack.call_args.args[0]
    message.edit_text.assert_not_awaited()
    assert not await FastingRepository().history(820001, 10)
    await _fasting_button("fast_missed")
    message = await _fasting_button("fast_completed")
    assert "Все дни поста восполнены" in message.edit_text.call_args.args[0]
    assert "fast_completed" not in str(message.answer.call_args.kwargs["reply_markup"])
    message = await _fasting_button("fast_missed")
    receipt = message.edit_text.call_args
    assert receipt.kwargs["reply_markup"] is None
    assert "Пропущено дней поста: 1 → 2" in receipt.args[0]
    assert "Осталось восполнить: 0 → 1" in receipt.args[0]
    assert "%" not in receipt.args[0] and "Все дни поста восполнены" not in receipt.args[0]
    message.answer.assert_awaited_once()
    assert message.answer.call_args.args == ("📿 Посты",)
    buttons = message.answer.call_args.kwargs["reply_markup"].inline_keyboard
    assert {button.callback_data for row in buttons for button in row} >= {"fast_missed", "fast_completed", "fast_history"}
    await _fasting_button("fast_adjust_completed_3")
    assert len(await FastingRepository().history(820001, 10)) == 3


async def test_fasting_history_includes_web_changes_and_reset_requires_current_totals(temp_db):
    from app.core.database.repositories.fasting_repository import FastingRepository

    await db_manager.initialize_database()
    await UserService().get_or_create_user(820001)
    await UserService().complete_registration(820001)
    repo = FastingRepository()
    await repo.apply(820001, "missed", 6, source="web")
    prompt = await _fasting_button("fast_reset")
    confirm = prompt.edit_text.call_args.kwargs["reply_markup"].inline_keyboard[0][1].callback_data
    await repo.apply(820001, "completed", 1, source="web")
    await _fasting_button(confirm)
    assert (await UserRepository().get_user_by_telegram_id(820001)).fasting_missed_days == 6
    for _ in range(3):
        await _fasting_button("fast_completed")
    prompt = await _fasting_button("fast_reset")
    confirm = prompt.edit_text.call_args.kwargs["reply_markup"].inline_keyboard[0][1].callback_data
    message = await _fasting_button(confirm)
    receipt = message.edit_text.call_args.args[0]
    assert "6 → 0" in receipt and "4 → 0" in receipt and "2 → 0" in receipt
    group_message = await _fasting_button("fast_history", chat_type="group")
    group_message.edit_text.assert_not_awaited()
    assert group_message.ack.call_args.kwargs["show_alert"]
    message = await _fasting_button("fast_history")
    assert "Дни поста обнулены" in message.edit_text.call_args.args[0]
    next_page = message.edit_text.call_args.kwargs["reply_markup"].inline_keyboard[0][0].callback_data
    earlier = await _fasting_button(next_page)
    assert "Сайт" in earlier.edit_text.call_args.args[0] and "0 → 6" in earlier.edit_text.call_args.args[0]
    assert [event.action for event in await repo.history(820001, 10)] == ["reset"] + 4 * ["completed"] + ["missed"]


async def test_fasting_preview_warns_about_reset_and_cannot_erase_new_marks(temp_db):
    from app.bot.handlers.user.fasting import process_manual_fast_days, save_calculation_result
    from app.core.database.repositories.fasting_repository import FastingRepository

    await db_manager.initialize_database()
    await UserService().get_or_create_user(820001)
    await UserService().complete_registration(820001)
    repo = FastingRepository()
    await repo.apply(820001, "missed", 5, source="web")
    await repo.apply(820001, "completed", 1, source="web")
    state = AsyncMock()
    message = MagicMock(text="12", answer=AsyncMock(return_value=MagicMock(message_id=7)))
    message.from_user.id = 820001
    callback = MagicMock(answer=AsyncMock())
    callback.message.message_id = 7
    callback.from_user.id = 820001
    callback.message.edit_text = AsyncMock()
    callback.message.answer = AsyncMock()
    await process_manual_fast_days(message, state)
    assert "Сохранить эти отметки или обнулить" in message.answer.call_args.args[0]
    callback.data = "fast_confirm_clear"
    state.get_data.return_value = state.update_data.call_args.kwargs
    await repo.apply(820001, "completed", 1, source="web")
    await save_calculation_result(callback, state)
    user = await UserRepository().get_user_by_telegram_id(820001)
    assert (user.fasting_missed_days, user.fasting_completed_days) == (5, 2)

    await process_manual_fast_days(message, state)
    state.get_data.return_value = state.update_data.call_args.kwargs
    await save_calculation_result(callback, state)
    event, = await repo.history(820001, 1)
    assert (event.action, event.missed_before, event.missed_after) == ("manual", 5, 12)
    assert (event.completed_before, event.completed_after) == (2, 0)


def test_fasting_signs_match_the_counter_they_increment():
    from app.bot.keyboards.user.fasting import get_fasting_keyboard

    row = get_fasting_keyboard().inline_keyboard[0]
    assert [(button.text, button.callback_data) for button in row] == [
        ("−1 Пропуск", "fast_missed"), ("+1 Восполнить", "fast_completed"),
    ]
    only_missed, = get_fasting_keyboard(can_complete=False).inline_keyboard[0]
    assert only_missed.callback_data == "fast_missed"


async def test_bot_recalculation_preserves_completed_by_default(temp_db):
    from app.bot.handlers.user.fasting import save_calculation_result
    from app.core.database.repositories.fasting_repository import FastingRepository

    await db_manager.initialize_database()
    await UserService().get_or_create_user(820001)
    await UserService().complete_registration(820001)
    repo = FastingRepository()
    await repo.apply(820001, "missed", 100, source="web")
    await repo.apply(820001, "completed", 20, source="web")
    state = AsyncMock()
    state.get_data.return_value = dict(calculation_result=30, calculation_action="calculation",
                                       previous_counts=(100, 20), preview_id=7)
    callback = MagicMock(data="fast_confirm_save", answer=AsyncMock())
    callback.message.message_id = 7
    callback.from_user.id = 820001
    callback.message.edit_text = AsyncMock()
    callback.message.answer = AsyncMock()
    await save_calculation_result(callback, state)
    event, = await repo.history(820001, 1)
    assert (event.missed_after, event.completed_after, event.remaining_after) == (30, 20, 10)
