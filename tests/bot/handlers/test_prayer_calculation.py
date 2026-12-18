from datetime import date
from itertools import count
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from aiogram.types import Update

from app.bot.handlers import register_all_handlers
from app.bot.states.prayer_calculation import PrayerCalculationStates as States
from app.core.database.connection import db_manager
from app.core.services.prayer_service import PrayerService
from app.core.services.user_service import UserService


@pytest.fixture(scope="module")
def dispatcher():
    dp = Dispatcher(events_isolation=SimpleEventIsolation())
    register_all_handlers(dp)
    return dp


@pytest.fixture
async def telegram(temp_db, dispatcher):
    await db_manager.initialize_database()
    user_id = 820002
    user = {"id": user_id, "is_bot": False, "first_name": "Test"}
    chat = {"id": user_id, "type": "private"}
    ids = count(1)
    transport = AsyncMock(return_value=True)
    bot = Bot("123456:local-test", session=transport)
    state = dispatcher.fsm.get_context(bot, user_id, user_id)
    await state.clear()

    await UserService().get_or_create_user(telegram_id=user_id)
    service = PrayerService()
    await service.set_user_prayers(user_id, {"fajr": 10, "zuhr_safar": 7})
    await service.update_prayer_count(user_id, "fajr", 3)

    async def feed(*, message=None, button=None):
        update_id = next(ids)
        event = {"message_id": update_id, "date": 1700000000, "chat": chat}
        if button is None:
            update = {"message": {**event, "from": user, "text": message}}
        else:
            update = {"callback_query": {
                "id": str(update_id), "from": user, "chat_instance": "test", "data": button,
                "message": event,
            }}
        transport.reset_mock()
        await dispatcher.feed_update(bot, Update.model_validate({"update_id": update_id, **update}))
        return [call.args[1] for call in transport.await_args_list]

    return service, user_id, state, feed


@pytest.mark.parametrize(("step", "text", "expected"), [
    (States.male_prayer_start_date_input, "21.01.2020", 20),
    (States.male_learning_final_count_input, "20", 20),
    (States.manual_input_count, "20", 20),
    (States.female_prayer_start_date_input, "21.01.2020", 17),
], ids=["male-dates", "male-guide", "manual-count", "female-details"])
async def test_last_input_previews_and_only_the_matching_draft_can_save(telegram, step, text, expected):
    service, user_id, state, feed = telegram

    async def prayer_totals():
        return [(p.prayer_type, p.total_missed, p.completed) for p in await service.get_user_prayers(user_id)]

    async def preview():
        await state.set_data({"maturity_date": date(2020, 1, 1)})
        await state.set_state(step)
        sent, = await feed(message=text)
        assert isinstance(sent, SendMessage)
        assert f"Фаджр: пропущено 10 → {expected}, восполнено 3, останется {expected - 3}" in sent.text
        save, cancel = sent.reply_markup.inline_keyboard[0]
        return save.callback_data, cancel.callback_data

    original = await prayer_totals()
    save_old, cancel_old = await preview()
    assert await prayer_totals() == original
    await feed(button=cancel_old)
    assert await state.get_state() is None
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).total_missed == 10

    save_new, _ = await preview()
    stale, = await feed(button=save_old)
    assert isinstance(stale, AnswerCallbackQuery) and stale.show_alert
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).total_missed == 10
    await service.update_prayer_count(user_id, "fajr", 1)

    _, result = await feed(button=save_new)

    assert isinstance(result, EditMessageText) and "Расчёт сохранён" in result.text
    assert await state.get_state() is None
    prayers = {p.prayer_type: p for p in await service.get_user_prayers(user_id)}
    assert (prayers["fajr"].total_missed, prayers["fajr"].completed) == (expected, 4)
    assert prayers["zuhr_safar"].total_missed == 7


async def test_individual_input_preserves_progress_and_reconfirms_changed_totals(telegram):
    service, user_id, state, feed = telegram
    await state.set_state(States.manual_input_individual)
    await state.set_data({"individual_prayers": {"fajr": 0}})
    _, preview = await feed(button="finish_individual_input")
    save = preview.reply_markup.inline_keyboard[0][0].callback_data

    await service.increase_missed_prayers(user_id, "fajr", 1)
    _, refreshed = await feed(button=save)

    assert "пропущено 11 → 0, восполнено 3, останется 0" in refreshed.text
    new_save = refreshed.reply_markup.inline_keyboard[0][0].callback_data
    await feed(button=new_save)
    prayer = await service.prayer_repo.get_prayer(user_id, "fajr")
    assert (prayer.total_missed, prayer.completed, prayer.remaining) == (0, 3, 0)
    assert (await service.prayer_repo.get_prayer(user_id, "zuhr_safar")).total_missed == 7


async def test_reset_requires_confirmation_and_detects_new_completed_marks(telegram):
    service, user_id, state, feed = telegram
    await service.update_prayer_count(user_id, "zuhr_safar", 2)
    await state.set_state(States.manual_input_count)
    preview, = await feed(message="20")
    reset = preview.reply_markup.inline_keyboard[1][0].callback_data
    forged = reset.replace("prayer_calc_reset:", "prayer_calc_confirm_reset:")
    rejected, = await feed(button=forged)
    assert rejected.show_alert

    _, warning = await feed(button=reset)
    assert "Фаджр: восполнено 3 → 0, останется 20" in warning.text
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).completed == 3
    confirm = warning.reply_markup.inline_keyboard[0][0].callback_data
    await service.update_prayer_count(user_id, "fajr", 1)
    _, refreshed = await feed(button=confirm)
    assert "восполнено 4, останется 16" in refreshed.text
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).completed == 4

    _, warning = await feed(button=refreshed.reply_markup.inline_keyboard[1][0].callback_data)
    await feed(button=warning.reply_markup.inline_keyboard[0][0].callback_data)
    prayer = await service.prayer_repo.get_prayer(user_id, "fajr")
    assert (prayer.total_missed, prayer.completed, prayer.remaining) == (20, 0, 20)
    assert (await service.prayer_repo.get_prayer(user_id, "zuhr_safar")).completed == 2
    assert await state.get_state() is None

    await state.set_state(States.manual_input_count)
    preview, = await feed(message="20")
    assert len(preview.reply_markup.inline_keyboard) == 1


async def test_telegram_marks_are_independent_and_undo_is_bound_to_the_mark(telegram):
    service, user_id, _, feed = telegram

    async def counts():
        prayer = await service.prayer_repo.get_prayer(user_id, "fajr")
        return prayer.total_missed, prayer.completed, prayer.remaining

    _, menu = await feed(button="category_regular")
    buttons = {b.callback_data: b.text for row in menu.reply_markup.inline_keyboard for b in row}
    assert buttons["prayer_dec_fajr"] == "Восполнить"
    assert buttons["prayer_inc_fajr"] == "Добавить пропуск"
    _, after_miss = await feed(button="prayer_inc_fajr")
    assert await counts() == (11, 3, 8)
    undo = after_miss.reply_markup.inline_keyboard[0][0].callback_data
    await feed(button=undo)
    assert await counts() == (10, 3, 7)
    stale, = await feed(button=undo)
    assert stale.show_alert
    _, completed = await feed(button="prayer_dec_fajr")
    assert await counts() == (10, 4, 6)
    await feed(button=completed.reply_markup.inline_keyboard[0][0].callback_data)
    assert await counts() == (10, 3, 7)
    await feed(button="prayer_adjust:fajr:miss:5")
    assert await counts() == (15, 3, 12)
    await feed(button="fast_adjust_fajr_1")
    assert await counts() == (16, 3, 13)
    await feed(button="prayer_adjust:fajr:complete:10")
    assert await counts() == (16, 13, 3)
    rejected, = await feed(button="prayer_adjust:fajr:complete:5")
    assert rejected.show_alert
    assert await counts() == (16, 13, 3)
    await feed(button="prayer_inc_asr_safar")
    assert (await service.prayer_repo.get_prayer(user_id, "asr_safar")).remaining == 1
    await feed(button="prayer_dec_asr_safar")
    _, safar = await feed(button="category_safar")
    buttons = [b.callback_data for row in safar.reply_markup.inline_keyboard for b in row]
    assert "prayer_inc_asr_safar" in buttons and "prayer_dec_asr_safar" not in buttons


async def test_telegram_language_and_individual_reset_scope(telegram):
    service, user_id, state, feed = telegram
    await UserService().set_language(user_id, "en")
    await service.update_prayer_count(user_id, "zuhr_safar", 2)
    await state.set_state(States.manual_input_individual)
    await state.set_data({"individual_prayers": {"zuhr_safar": 12}})
    _, preview = await feed(button="finish_individual_input")
    assert "You’ve made up 2" in preview.text
    _, warning = await feed(button=preview.reply_markup.inline_keyboard[1][0].callback_data)
    assert "Reset made-up counts" in warning.text
    await feed(button=warning.reply_markup.inline_keyboard[0][0].callback_data)
    prayer = await service.prayer_repo.get_prayer(user_id, "zuhr_safar")
    assert (prayer.total_missed, prayer.completed) == (12, 0)
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).completed == 3

    await UserService().set_language(user_id, "tt")
    _, menu = await feed(button="category_regular")
    assert menu.reply_markup.inline_keyboard[1][0].text == "Тутыру"


async def test_telegram_manual_completion_rejects_stale_input(telegram):
    service, user_id, state, feed = telegram
    await feed(button="manual_input_fajr")
    await service.update_prayer_count(user_id, "fajr", 1)
    result, = await feed(message="2")
    assert "недоступно" in result.text
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).completed == 4
    assert await state.get_state() is None


async def test_full_prayer_reset_requires_current_confirmation_and_unchanged_counts(telegram):
    service, user_id, state, feed = telegram

    async def prompt():
        _, message = await feed(button="reset_prayers")
        assert "сафар" in message.text and "Пропущено 17" in message.text
        return [b.callback_data for b in message.reply_markup.inline_keyboard[0]]

    legacy, = await feed(button="confirm_reset")
    assert legacy.show_alert
    old, cancel = await prompt()
    await feed(button=cancel)
    current, _ = await prompt()
    stale, = await feed(button=old)
    assert stale.show_alert
    await service.update_prayer_count(user_id, "fajr", 1)
    _, warning = await feed(button=current)
    assert "не сброшены" in warning.text
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).completed == 4
    latest, _ = await prompt()
    await feed(button=latest)
    assert await state.get_state() is None
    assert await service.get_user_prayers(user_id) == []
    await service.increase_missed_prayers(user_id, "fajr")
    stale, = await feed(button=latest)
    assert stale.show_alert
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).remaining == 1


@pytest.mark.parametrize("language", ["ru", "tt", "en"])
async def test_mark_summary_has_line_breaks_and_no_dead_manual_button(telegram, language):
    _, user_id, _, feed = telegram
    await UserService().set_language(user_id, language)
    _, result = await feed(button="prayer_info_asr")
    assert len(result.text.splitlines()) == 2 and "\\n" not in result.text
    assert "manual_input_asr" not in {b.callback_data for row in result.reply_markup.inline_keyboard for b in row}
    _, result = await feed(button="prayer_inc_asr")
    assert len(result.text.splitlines()) == 4


async def test_progress_uses_the_remaining_debt_of_each_prayer(telegram):
    service, user_id, _, feed = telegram
    await service.update_specific_prayers(user_id, {"fajr": 1, "zuhr_safar": 4})
    _, stats = await feed(button="show_stats")
    assert "20.0%" in stats.text.replace("\\", "")
    await service.update_specific_prayers(user_id, {"fajr": 0, "zuhr_safar": 0})
    _, stats = await feed(button="show_stats")
    assert "Восполнено: *3*" in stats.text and "%" not in stats.text


async def test_invalid_manual_input_does_not_replace_existing_counts(telegram):
    service, user_id, state, feed = telegram
    await state.set_state(States.manual_input_count)
    for value in (None, str(10**30)):
        message, = await feed(message=value)
        assert "❌" in message.text and not message.reply_markup
        assert await state.get_state() == States.manual_input_count.state
        assert (await service.prayer_repo.get_prayer(user_id, "fajr")).total_missed == 10


async def test_legacy_fasting_button_does_not_update_prayer_counts(telegram):
    service, user_id, _, feed = telegram
    await service.user_repo.update_user(user_id, is_registered=True)
    await feed(button="fast_adjust_missed_3")
    assert (await service.user_repo.get_user_by_telegram_id(user_id)).fasting_missed_days == 3
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).total_missed == 10
