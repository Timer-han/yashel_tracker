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
