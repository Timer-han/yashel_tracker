from datetime import date

import pytest

from app.core.database.repositories import calendar_repository as cal
from app.core.calendar_edit import CalendarEdit
from app.core.database.repositories.fasting_repository import FastingRepository
from unittest.mock import AsyncMock, MagicMock

from app.bot.handlers.user.fasting import router
from app.core.database.connection import db_manager
from app.core.database.repositories.user_repository import UserRepository
from app.core.services.user_service import UserService


@pytest.fixture(autouse=True)
def stable_day(monkeypatch):
    for module in ("calendar_repository", "fasting_repository"):
        monkeypatch.setattr(f"app.core.database.repositories.{module}.calendar_today", lambda: date(2026,12,30))


def buttons(message, *, sent=False):
    method = message.answer if sent else message.edit_text
    return [b for row in method.call_args.kwargs["reply_markup"].inline_keyboard for b in row]


def button(message, prefix, *, sent=False):
    return next(b.callback_data for b in buttons(message, sent=sent) if b.callback_data.startswith(prefix))


async def test_quick_fasting_buttons_update_the_counter_and_return_to_menu(temp_db):
    await db_manager.initialize_database()
    await UserService().get_or_create_user(telegram_id=820001)
    await UserService().complete_registration(telegram_id=820001, gender="male")

    callback = MagicMock(data="fast_adjust_missed_3", answer=AsyncMock())
    callback.from_user.id = 820001
    callback.message.chat.type = "private"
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
    menu = await _fasting_button("fast_missed")
    message = await _fasting_button(button(menu, "fd:regular:", sent=True))
    assert "Все дни поста восполнены" in message.edit_text.call_args.args[0]
    assert "fast_completed" not in str(message.answer.call_args.kwargs["reply_markup"])
    message = await _fasting_button("fast_missed")
    receipt = message.edit_text.call_args
    assert receipt.kwargs["reply_markup"] is None
    assert "Пропущено дней поста: 1 → 2" in receipt.args[0]
    assert "Осталось восполнить: 0 → 1" in receipt.args[0]
    assert "%" not in receipt.args[0] and "Все дни поста восполнены" not in receipt.args[0]
    message.answer.assert_awaited_once()
    assert message.answer.call_args.args[0].startswith("📿 Посты")
    buttons = message.answer.call_args.kwargs["reply_markup"].inline_keyboard
    assert {button.callback_data for row in buttons for button in row} >= {"fast_missed", "fast_history"}
    assert not any(b.callback_data.startswith("fd:regular:") for row in buttons for b in row)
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
    for day in [25, 26, 27]:
        picker = await _fasting_button("fm:2026-12")
        prompt = await _fasting_button(button(picker, f"fd:pick:2026-12-{day}"))
        await _fasting_button(button(prompt, "fd:past:"))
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


async def test_fasting_signs_match_the_counter_they_increment(temp_db):
    await db_manager.initialize_database()
    await UserService().get_or_create_user(820001)
    await UserService().complete_registration(820001)
    menu = await _fasting_button("fast_done")
    assert buttons(menu)[0].text == "−1 Пропуск"
    assert not any(b.callback_data.startswith("fd:regular:") for b in buttons(menu))
    menu = await _fasting_button("fast_missed")
    missed, completed = buttons(menu, sent=True)[:2]
    assert missed.callback_data == "fast_missed"
    assert completed.text == "+1 Сегодня" and completed.callback_data.startswith("fd:regular:")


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


async def setup_calendar():
    await db_manager.initialize_database()
    await UserService().get_or_create_user(820001)
    await UserService().complete_registration(820001)
    await FastingRepository().apply(820001, "missed", 4, source="web")
    return await cal.fasting_calendar(820001)


async def test_past_dates_are_dated_once_and_can_be_calendar_only(temp_db):
    initial = await setup_calendar()
    menu = await _fasting_button("fast_done")
    picker = await _fasting_button(button(menu,"fm:"))
    assert not any(b.callback_data.startswith("fd:pick:2026-12-30") for b in buttons(picker))
    assert all(0 < len(b.callback_data.encode()) <= 64 for b in buttons(picker))
    previous = await _fasting_button(button(picker,"fm:2026-11"))
    prompt = await _fasting_button(button(previous,"fd:pick:2026-11-25:"))
    save = button(prompt,"fd:past:")
    receipt = await _fasting_button(save)
    assert "25.11.2026" in receipt.edit_text.call_args.args[0]
    await _fasting_button(save)
    await _fasting_button("fast_completed")
    current = await cal.fasting_calendar(820001)
    assert current["days"] == {"2026-11-25":"regular"}
    assert current["totals"]["fasting_remaining_days"] == 3
    assert (await FastingRepository().history(820001,1))[0].source=="bot"
    await _fasting_button(button(receipt,"fd:clear:"))
    assert (await cal.fasting_calendar(820001))["totals"] == initial["totals"]
    picker = await _fasting_button("fm:2026-11")
    prompt = await _fasting_button(button(picker,"fd:pick:2026-11-25:"))
    await _fasting_button(button(prompt,"fd:record:"))
    result = await cal.fasting_calendar(820001)
    assert result["days"] == {"2026-11-25":"recorded"}
    assert result["totals"] == initial["totals"]


async def test_ramadan_today_and_midnight(temp_db, monkeypatch):
    initial = await setup_calendar()
    old = button(await _fasting_button("fast_done"), "fd:regular:")
    monkeypatch.setattr(cal, "calendar_today", lambda:date(2026,3,19))
    await _fasting_button(old)
    menu = await _fasting_button("fast_done")
    assert "Рамадан" in menu.edit_text.call_args.args[0]
    assert "fast_missed" not in [b.callback_data for b in buttons(menu)]
    kept = await _fasting_button(button(menu,"fd:observed:"))
    result = await cal.fasting_calendar(820001)
    assert result["days"] == {"2026-03-19":"observed"} and result["totals"] == initial["totals"]
    await _fasting_button(button(kept,"fd:clear:",sent=True))
    menu = await _fasting_button("fast_done")
    prompt = await _fasting_button(button(menu,"fd:askMiss:"))
    assert not (await cal.fasting_calendar(820001))["days"]
    save = button(prompt,"fd:missed:")
    await _fasting_button(save)
    await _fasting_button(save)
    result = await cal.fasting_calendar(820001)
    assert result["days"] == {"2026-03-19":"counted"}
    assert result["totals"]["fasting_missed_days"] == 5


async def test_kaffarat_and_past_exclusions(temp_db):
    initial = await setup_calendar()
    state = await cal.fasting_calendar(820001,CalendarEdit(action="create",quantity=2,revision=initial["revision"]))
    kid = state["kaffarats"][1]["id"]
    await cal.fasting_calendar(820001,CalendarEdit(action="start",day=date(2026,11,24),
                               kaffarat_id=kid,revision=state["revision"]))
    menu = await _fasting_button("fast_done")
    assert "Каффарат №2" in menu.edit_text.call_args.args[0]
    kept = await _fasting_button(button(menu,"fd:kaffarat:"))
    state = await cal.fasting_calendar(820001)
    assert state["owners"] == {"2026-12-30":kid} and state["totals"] == initial["totals"]
    assert "подряд 1 из 60" in kept.edit_text.call_args.args[0]
    await _fasting_button(button(kept,"fd:clear:",sent=True))
    menu = await _fasting_button("fast_done")
    prompt = await _fasting_button(button(menu,"fd:askSkip:"))
    await _fasting_button(button(prompt,"fd:skip:"))
    state = await cal.fasting_calendar(820001)
    assert state["days"] == {"2026-12-30":"skip"} and state["totals"] == initial["totals"]
    for day in ("2026-11-24","2026-03-19","2026-12-31"):
        picker = await _fasting_button("fm:"+day[:7])
        assert not any(b.callback_data.startswith("fd:pick:"+day) for b in buttons(picker))
        await _fasting_button("fd:past:"+day+":"+state["revision"][:24])
    assert await cal.fasting_calendar(820001) == state


async def test_bot_rechecks_website_changes_and_private_chat(temp_db):
    initial = await setup_calendar()
    menu = await _fasting_button("fast_done")
    save = button(menu,"fd:regular:")
    await _fasting_button(save,chat_type="group")
    assert await cal.fasting_calendar(820001) == initial
    changed = await cal.fasting_calendar(820001,CalendarEdit(action="regular",day=initial["today"],
                                include=True,revision=initial["revision"]))
    await _fasting_button(save)
    assert await cal.fasting_calendar(820001) == changed


async def test_bot_final_kaffarat_day_and_undo(temp_db):
    from datetime import timedelta

    state = await setup_calendar()
    start = state["today"] - timedelta(days=59)
    state = await cal.fasting_calendar(820001, CalendarEdit(action="start", day=start, revision=state["revision"]))
    state = await cal.fasting_calendar(820001, CalendarEdit(
        action="kaffarat", dates=[start + timedelta(days=n) for n in range(59)], revision=state["revision"],
    ))
    menu = await _fasting_button("fast_done")
    receipt = await _fasting_button(button(menu,"fd:kaffarat:"))
    assert "Все 60 дней отмечены" in receipt.edit_text.call_args.args[0]
    assert (await cal.fasting_calendar(820001))["plan"]["streak"] == 60
    await _fasting_button(button(receipt,"fd:clear:",sent=True))
    assert await cal.fasting_calendar(820001) == state


async def test_no_debt_and_leap_day_picker(temp_db):
    await db_manager.initialize_database()
    await UserService().get_or_create_user(820001)
    await UserService().complete_registration(820001)
    picker = await _fasting_button("fm:2024-02")
    assert "Февраль 2024" in picker.edit_text.call_args.args[0]
    prompt = await _fasting_button(button(picker, "fd:pick:2024-02-29"))
    assert not any(b.callback_data.startswith("fd:past:") for b in buttons(prompt))
    await _fasting_button(button(prompt,"fd:record:"))
    state = await cal.fasting_calendar(820001)
    assert state["days"] == {"2024-02-29":"recorded"}
    assert not any(state["totals"].values())
    assert await FastingRepository().history(820001, 10) == []
