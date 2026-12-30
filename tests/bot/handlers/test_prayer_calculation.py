from datetime import date
from itertools import count
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from aiogram.types import Update

from app.bot.handlers import register_all_handlers
from app.bot.states.prayer_calculation import PrayerCalculationStates as States
from app.core.database.connection import db_manager
from app.core.i18n import SUPPORTED_LANGUAGES, t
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

    options = {}

    async def feed(*, message=None, button=None, delivery=None):
        # Resolve the current keyboard button. A full callback id replays that exact button.
        if button and button.startswith("calc:") and button.count(":") == 1:
            button = options[button]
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
        transport.side_effect = delivery
        await dispatcher.feed_update(bot, Update.model_validate({"update_id": update_id, **update}))
        sent = [call.args[1] for call in transport.await_args_list]
        for method in sent:
            markup = getattr(method, "reply_markup", None)
            for row in getattr(markup, "inline_keyboard", []):
                for item in row:
                    if item.callback_data and item.callback_data.startswith("calc:"):
                        options[item.callback_data.rsplit(":", 1)[0]] = item.callback_data
        return sent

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
        await state.set_data({"maturity_date": date(2020, 1, 1), "lang": "ru", "events": []})
        await state.set_state(step)
        sent, = await feed(message=text)
        if step == States.female_prayer_start_date_input:
            await feed(button="calc:regular")
            await feed(message="5 28")
            _, sent = await feed(button="calc:calculate")
        assert isinstance(sent, SendMessage)
        assert t("prayers.preview", "ru", name="Фаджр", previous=10, total=expected,
                 completed=3, remaining=expected - 3) in sent.text
        save, reset, cancel = [row[0] for row in sent.reply_markup.inline_keyboard]
        assert reset.callback_data.startswith("prayer_calc_reset:")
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
    assert f"Фаджр · {expected - 4}" in result.text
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

    assert t("prayers.preview", "ru", name="Фаджр", previous=11, total=0, completed=3, remaining=0) in refreshed.text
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
    assert t("prayers.reset_line", "ru", name="Фаджр", completed=3, remaining=20) in warning.text
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).completed == 3
    confirm = warning.reply_markup.inline_keyboard[0][0].callback_data
    await service.update_prayer_count(user_id, "fajr", 1)
    _, refreshed = await feed(button=confirm)
    assert "Уже восполнено — 4" in refreshed.text and "Фаджр — 16" in refreshed.text
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).completed == 4

    _, warning = await feed(button=refreshed.reply_markup.inline_keyboard[1][0].callback_data)
    await feed(button=warning.reply_markup.inline_keyboard[0][0].callback_data)
    prayer = await service.prayer_repo.get_prayer(user_id, "fajr")
    assert (prayer.total_missed, prayer.completed, prayer.remaining) == (20, 0, 20)
    assert (await service.prayer_repo.get_prayer(user_id, "zuhr_safar")).completed == 2
    assert await state.get_state() is None

    await state.set_state(States.manual_input_count)
    preview, = await feed(message="20")
    assert [row[0].callback_data.split(":")[0] for row in preview.reply_markup.inline_keyboard] == [
        "prayer_calc_save", "prayer_calc_cancel",
    ]


async def test_telegram_marks_are_independent_and_undo_is_bound_to_the_mark(telegram):
    service, user_id, _, feed = telegram

    async def counts():
        prayer = await service.prayer_repo.get_prayer(user_id, "fajr")
        return prayer.total_missed, prayer.completed, prayer.remaining

    _, menu = await feed(button="category_regular")
    rows = menu.reply_markup.inline_keyboard
    assert len(rows) == 7
    assert [b.text for b in rows[0]] == ["Фаджр 7", "Восполнить", "Пропуск +1"]
    assert [b.callback_data for b in rows[0]] == ["prayer_info_fajr", "prayer_dec_fajr", "prayer_inc_fajr"]
    assert [b.callback_data for b in rows[1]] == ["prayer_info_zuhr", "prayer_inc_zuhr"]
    assert [b.callback_data for b in rows[-1]] == ["switch_to_safar", "back_to_categories"]
    _, missed_receipt, after_miss = await feed(button="prayer_inc_fajr")
    assert isinstance(missed_receipt, EditMessageText) and missed_receipt.reply_markup is None
    assert isinstance(after_miss, SendMessage)
    assert await counts() == (11, 3, 8)
    rows = after_miss.reply_markup.inline_keyboard
    assert len(rows) == 7 and rows[0][0].text == "Фаджр 8"
    undo = rows[-1][0].callback_data
    assert undo.startswith("prayer_undo:fajr:")
    assert [b.callback_data for b in rows[-1][1:]] == ["switch_to_safar", "back_to_categories"]
    _, undo_receipt, menu = await feed(button=undo)
    assert t("prayers.undone") in undo_receipt.text and undo_receipt.reply_markup is None
    assert isinstance(menu, SendMessage) and len(menu.reply_markup.inline_keyboard) == 7
    assert await counts() == (10, 3, 7)
    stale, = await feed(button=undo)
    assert stale.show_alert
    _, receipt, completed = await feed(button="prayer_dec_fajr")
    assert isinstance(receipt, EditMessageText) and receipt.reply_markup is None
    assert "Восполнено +1" in receipt.text and "Фаджр · Осталось 6" in receipt.text
    assert isinstance(completed, SendMessage) and completed.reply_markup.inline_keyboard[0][0].text == "Фаджр 6"
    assert await counts() == (10, 4, 6)
    await feed(button=completed.reply_markup.inline_keyboard[-1][0].callback_data)
    assert await counts() == (10, 3, 7)
    await feed(button="prayer_adjust:fajr:miss:5")
    assert await counts() == (15, 3, 12)
    await feed(button="fast_adjust_fajr_1")
    assert await counts() == (16, 3, 13)
    _, receipt, adjustments = await feed(button="prayer_adjust:fajr:complete:10")
    assert receipt.reply_markup is None and "Восполнено +10" in receipt.text
    assert isinstance(adjustments, SendMessage) and adjustments.text == "Фаджр"
    assert adjustments.reply_markup.inline_keyboard[0][0].callback_data.startswith("prayer_undo:fajr:")
    assert await counts() == (16, 13, 3)
    rejected, = await feed(button="prayer_adjust:fajr:complete:5")
    assert rejected.show_alert
    assert await counts() == (16, 13, 3)
    await feed(button="prayer_inc_asr_safar")
    assert (await service.prayer_repo.get_prayer(user_id, "asr_safar")).remaining == 1
    await feed(button="prayer_dec_asr_safar")
    _, safar = await feed(button="category_safar")
    assert len(safar.reply_markup.inline_keyboard) == 4
    buttons = [b.callback_data for row in safar.reply_markup.inline_keyboard for b in row]
    assert "prayer_inc_asr_safar" in buttons and "prayer_dec_asr_safar" not in buttons


async def test_telegram_language_and_individual_reset_scope(telegram):
    service, user_id, state, feed = telegram
    await UserService().set_language(user_id, "en")
    await service.update_prayer_count(user_id, "zuhr_safar", 2)
    await state.set_state(States.manual_input_individual)
    await state.set_data({"individual_prayers": {"zuhr_safar": 12}})
    _, preview = await feed(button="finish_individual_input")
    assert t("calc.manualResult", "en") in preview.text
    assert t("prayers.choice", "en", count=2) in preview.text
    _, warning = await feed(button=preview.reply_markup.inline_keyboard[1][0].callback_data)
    assert t("prayers.reset_warning", "en") in warning.text
    await feed(button=warning.reply_markup.inline_keyboard[0][0].callback_data)
    prayer = await service.prayer_repo.get_prayer(user_id, "zuhr_safar")
    assert (prayer.total_missed, prayer.completed) == (12, 0)
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).completed == 3

    await UserService().set_language(user_id, "tt")
    _, menu = await feed(button="category_regular")
    assert menu.reply_markup.inline_keyboard[0][1].text == "Тутыру"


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
    _, receipt, result = await feed(button="prayer_inc_asr")
    assert len(receipt.text.splitlines()) == 3 and receipt.reply_markup is None
    assert isinstance(result, SendMessage) and result.text == t("prayers.regular", language)
    assert len(result.reply_markup.inline_keyboard) == 7
    assert result.reply_markup.inline_keyboard[-1][0].text == t("prayers.undoShort", language)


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
        assert message.text == t("calc.numberError" if value is None else "calc.tooLarge") and not message.reply_markup
        assert await state.get_state() == States.manual_input_count.state
        assert (await service.prayer_repo.get_prayer(user_id, "fajr")).total_missed == 10


async def test_legacy_fasting_button_does_not_update_prayer_counts(telegram):
    service, user_id, _, feed = telegram
    await service.user_repo.update_user(user_id, is_registered=True)
    await feed(button="fast_adjust_missed_3")
    assert (await service.user_repo.get_user_by_telegram_id(user_id)).fasting_missed_days == 3
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).total_missed == 10


async def start_female(telegram, mode):
    service, user_id, state, feed = telegram
    await service.user_repo.update_user(user_id, gender="female")
    menu, = await feed(message="🔢 Расчет намазов")
    assert [row[0].callback_data for row in menu.reply_markup.inline_keyboard] == [
        "manual_individual", "female_manual", "female_know_maturity",
    ]
    _, prompt = await feed(button=mode)
    return prompt


@pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
async def test_manual_hint_uses_saved_marks_for_the_selected_prayer_only(telegram, lang):
    service, user_id, _, feed = telegram
    await UserService().set_language(user_id, lang)
    menu = await start_female(telegram, "manual_individual")
    assert menu.text == t("calc.individual", lang)
    assert [len(row) for row in menu.reply_markup.inline_keyboard] == [3, 3, 3]
    _, prompt = await feed(button="input_individual_zuhr_safar")
    assert prompt.text == t("prayers.zuhr_safar", lang) + "\n\n" + t("calc.prompt", lang)
    draft, = await feed(message="12")
    assert [len(row) for row in draft.reply_markup.inline_keyboard] == [3, 3, 3, 1]
    _, prompt = await feed(button="input_individual_zuhr_safar")
    assert t("calc.draftCount", lang, count=12) in prompt.text
    await feed(message="15")
    await service.update_prayer_count(user_id, "fajr", 1)
    _, prompt = await feed(button="input_individual_fajr")
    assert t("calc.manualHint", lang, count=4) in prompt.text and "4" in prompt.text
    await feed(message="20")
    _, preview = await feed(button="finish_individual_input")
    assert t("prayers.previewPrevious", lang, name=t("prayers.zuhr_safar", lang),
             previous=7, remaining=15, total=15) in preview.text
    assert t("prayers.choice", lang, count=4) in preview.text


async def _manual_save_button(telegram):
    service, user_id, _, feed = telegram
    await service.update_prayer_count(user_id, "fajr", -3)
    await start_female(telegram, "manual_individual")
    _, prompt = await feed(button="input_individual_fajr")
    assert "восполнено" not in prompt.text.lower()
    await feed(message="3000")
    _, preview = await feed(button="finish_individual_input")
    assert "восполнено" not in preview.text.lower()
    return preview.reply_markup.inline_keyboard[0][0].callback_data


@pytest.mark.parametrize("error", [TelegramNetworkError, TelegramBadRequest])
async def test_save_confirmation_survives_failed_callback_answer(telegram, error):
    service, user_id, state, feed = telegram
    save = await _manual_save_button(telegram)

    def fail_ack(bot, method, **kwargs):
        if isinstance(method, AnswerCallbackQuery):
            raise error(method=method, message="Cannot answer query")
        return True

    ack, result = await feed(button=save, delivery=fail_ack)
    assert ack.text == "✅ Расчёт сохранён"
    assert isinstance(result, EditMessageText) and result.reply_markup is None
    assert "Расчёт сохранён" in result.text and "Фаджр · 3000" in result.text
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).remaining == 3000
    assert await state.get_state() is None and await state.get_data() == {}


async def test_retry_after_lost_edit_does_not_duplicate_mark_or_send_another_message(telegram):
    service, user_id, _, feed = telegram
    attempts = count()

    def lost_edit(bot, method, **kwargs):
        if isinstance(method, EditMessageText):
            if next(attempts) == 0:
                raise TelegramNetworkError(method=method, message="No response")
            raise TelegramBadRequest(method=method, message="Bad Request: message is not modified")
        return True

    _, first, retry, menu = await feed(button="prayer_dec_fajr", delivery=lost_edit)
    assert isinstance(retry, EditMessageText) and first.text == retry.text
    assert first.reply_markup is retry.reply_markup is None
    assert isinstance(menu, SendMessage) and len(menu.reply_markup.inline_keyboard) == 7
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).completed == 4


@pytest.mark.parametrize("fallback_fails", [False, True])
async def test_save_falls_back_to_new_message_and_undelivered_receipt_can_be_replayed(telegram, fallback_fails):
    service, user_id, state, feed = telegram
    save = await _manual_save_button(telegram)

    def uneditable(bot, method, **kwargs):
        if isinstance(method, EditMessageText):
            raise TelegramBadRequest(method=method, message="Message can't be edited")
        if fallback_fails:
            raise TelegramNetworkError(method=method, message="Network is unreachable")
        return True

    _, edit, fallback = await feed(button=save, delivery=uneditable)
    assert isinstance(fallback, SendMessage) and fallback.text == edit.text
    assert "Расчёт сохранён" in fallback.text and "Фаджр · 3000" in fallback.text
    assert await state.get_state() is None
    await service.increase_missed_prayers(user_id, "fajr", 1)
    if fallback_fails:
        _, receipt = await feed(button=save)
        assert "Расчёт сохранён" in receipt.text and "Фаджр · 3001" in receipt.text
    assert await state.get_data() == {}
    stale, = await feed(button=save)
    assert stale.show_alert
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).remaining == 3001


@pytest.mark.parametrize("mode", ["manual_individual", "female_manual", "female_know_maturity"])
async def test_three_female_modes_from_menu_to_save(telegram, mode):
    service, user_id, state, feed = telegram
    prompt = await start_female(telegram, mode)
    if mode == "manual_individual":
        await feed(button="input_individual_fajr")
        await feed(message="100")
        await feed(button="input_individual_asr_safar")
        await feed(message="0")
        _, preview = await feed(button="finish_individual_input")
        assert (await state.get_data())["totals"] == {"fajr": 100, "asr_safar": 0}
    elif mode == "female_manual":
        preview, = await feed(message="100")
    else:
        assert "1%" in prompt.text
        await feed(message="01.01.2020")
        await feed(message="10.04.2020")
        await feed(button="calc:known")
        await feed(message="0")
        _, preview = await feed(button="calc:calculate")
        assert t("calc.reserve", "ru", before=600, extra=6, after=606) in preview.text
    expected = 101 if mode == "female_know_maturity" else 100
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).total_missed == 10
    await feed(button=preview.reply_markup.inline_keyboard[0][0].callback_data)
    fajr = await service.prayer_repo.get_prayer(user_id, "fajr")
    assert (fajr.total_missed, fajr.completed) == (expected, 3)
    assert (await service.prayer_repo.get_prayer(user_id, "zuhr_safar")).total_missed == 7


@pytest.mark.parametrize("kind,after,total", [("birth", 3, 767), ("miscarriage", 10, 696)])
async def test_bot_handles_irregular_records_and_changed_cycle(telegram, kind, after, total):
    from datetime import timedelta

    _, _, state, feed = telegram
    await start_female(telegram, "female_know_maturity")

    async def enter_day(offset):
        await feed(message=(date(2015, 1, 1) + timedelta(days=offset)).strftime("%d.%m.%Y"))

    await enter_day(0)
    await enter_day(880)
    await feed(button="calc:sample")
    await feed(message="4 20 112")
    await feed(button=f"calc:{kind}")
    if kind == "miscarriage":
        await feed(button="calc:yes")
    await enter_day(280)
    await enter_day(560)
    await feed(message="41")
    assert await state.get_state() == States.female_nifas.state
    await feed(message="40")
    await enter_day(599)
    assert await state.get_state() == States.female_resume.state
    await feed(button="calc:skip")
    await feed(message=f"{after} 28")
    await feed(button="calc:onTime")
    await feed(message="1 0 0 0 0 0")
    _, preview = await feed(button="calc:calculate")
    assert "1%" in preview.text
    totals = (await state.get_data())["totals"]
    assert totals["fajr"] == total - 1 and totals["witr"] == total


@pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
async def test_calculation_explains_each_step_in_the_selected_language(telegram, lang):
    service, user_id, _, feed = telegram
    await service.user_repo.update_user(user_id, gender="female", language_code=lang)

    async def step(**kwargs):
        messages = await feed(**kwargs)
        reply = messages[-1]
        assert isinstance(reply, (SendMessage, EditMessageText))
        buttons = [b.text for row in getattr(reply.reply_markup, "inline_keyboard", []) for b in row]
        for text in [reply.text, *buttons]:
            assert "calc." not in text and "prayers." not in text
            assert "{" not in text and "}" not in text
        assert len(reply.text) <= 4096
        return reply.text

    intro = await step(message=t("menu.calculate_prayers", lang))
    assert "границах суток" not in intro and "1%" not in intro
    start = await step(button="female_know_maturity")
    assert "15.03.2010" in start and "1%" in start
    assert "10" in await step(message="01.01.2015")
    await step(message="30.05.2017")
    assert "5 28" in await step(button="calc:regular")
    await step(message="5 28")
    await step(button="calc:birth")
    assert t("calc.birthDate", lang) in await step(message="08.10.2015")
    await step(message="14.07.2016")
    assert "30.05.2017" in await step(message="40")
    menu = await step(message="30.05.2017")
    assert t("calc.absent", lang) in menu
    assert "12 0 0 0 0 2" in await step(button="calc:onTime")
    retry = await step(message="12 2")
    assert t("prayers.fajr", lang) in retry and t("prayers.witr", lang) in retry
    await step(message="12 0 0 0 0 2")
    preview = await step(button="calc:calculate")
    assert t("calc.review", lang) in preview
    assert t("calc.warning", lang) in preview
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).total_missed == 10


@pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
@pytest.mark.parametrize(("section", "action"), [
    ("mark_prayers", "category_regular"),
    ("settings", "change_gender"),
    ("fasting", "fast_calculate"),
])
async def test_main_menu_leaves_date_input_without_saving(telegram, lang, section, action):
    service, user_id, state, feed = telegram
    await service.user_repo.update_user(user_id, gender="female", is_registered=True, language_code=lang)
    await feed(message=t("menu.calculate_prayers", lang))
    await feed(button="female_know_maturity")
    await feed(message="01.01.2015")
    assert await state.get_state() == States.female_prayer_start_date_input.state

    reply, = await feed(message=t(f"menu.{section}", lang))
    assert await state.get_state() is None
    assert await state.get_data() == {}
    assert action in {btn.callback_data for row in reply.reply_markup.inline_keyboard for btn in row}
    fajr = await service.prayer_repo.get_prayer(user_id, "fajr")
    assert (fajr.total_missed, fajr.completed) == (10, 3)


@pytest.mark.parametrize("lang", ["ru", "tt", "en"])
async def test_translated_fallback_warning_and_change_to_exact_zero(telegram, lang):
    service, user_id, state, feed = telegram
    await service.user_repo.update_user(user_id, gender="female", language_code=lang)
    await feed(message=t("menu.calculate_prayers", lang))
    _, prompt = await feed(button="female_know_maturity")
    assert t("calc.periodHint", lang) in prompt.text
    await feed(message="01.01.2021")
    await feed(message="01.01.2022")
    await feed(button="calc:irregular")
    menu, = await feed(message="5,5")
    assert t("calc.assumed", lang) in menu.text
    await feed(button="calc:source")
    await feed(button="calc:known")
    await feed(message="0")
    _, preview = await feed(button="calc:calculate")
    assert t("calc.warning", lang) in preview.text and t("calc.assumed", lang) not in preview.text
    assert (await state.get_data())["totals"]["fajr"] == 368
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).total_missed == 10


async def test_settings_invalidates_the_save_button_of_an_unconfirmed_preview(telegram):
    service, user_id, state, feed = telegram
    await start_female(telegram, "female_manual")
    preview, = await feed(message="25")
    save = preview.reply_markup.inline_keyboard[0][0].callback_data
    await feed(message=t("menu.settings", "ru"))
    stale, = await feed(button=save)
    assert isinstance(stale, AnswerCallbackQuery) and stale.show_alert
    assert await state.get_state() is None
    assert (await service.prayer_repo.get_prayer(user_id, "fajr")).total_missed == 10


async def _start_known(telegram):
    _, _, _, feed = telegram
    await start_female(telegram, "female_know_maturity")
    await feed(message="01.01.2015")
    await feed(message="30.05.2017")
    await feed(button="calc:known")
    await feed(message="0")


async def _add_birth(feed, start="08.10.2015", end="14.07.2016", nifas="40"):
    await feed(button="calc:birth")
    await feed(message=start)
    await feed(message=end)
    return await feed(message=nifas)


async def test_known_to_estimate_prompts_without_duplicate_birth(telegram):
    _, _, state, feed = telegram
    await _start_known(telegram)
    await _add_birth(feed)
    await feed(button="calc:source")
    await feed(button="calc:irregular")
    resume, = await feed(message="5 28")
    assert await state.get_state() == States.female_resume.state
    assert "14.07.2016" in resume.text
    await feed(button="calc:skip")
    await feed(message="3 28")
    assert len((await state.get_data())["events"]) == 1
    await feed(button="calc:calculate")
    assert (await state.get_data())["totals"]["fajr"] == 767


async def test_revisit_earlier_events_in_order_and_skip_nifas_ending_at_boundary(telegram):
    _, _, state, feed = telegram
    await _start_known(telegram)
    await _add_birth(feed, "01.01.2017", "20.05.2017", "10")
    await _add_birth(feed)
    await _add_birth(feed, "01.01.2015", "01.09.2015", "5")
    await feed(button="calc:source")
    await feed(button="calc:regular")
    first, = await feed(message="5 28")
    assert "01.09.2015" in first.text
    await feed(button="calc:skip")
    _, second = await feed(button="calc:keepCycle")
    assert "14.07.2016" in second.text
    await feed(message="30.05.2017")
    assert await state.get_state() == States.female_events.state
    events = (await state.get_data())["events"]
    assert len(events) == 3 and events[1]["cycle_resume_date"] == date(2017, 5, 30)
    await feed(button="calc:source")
    await feed(button="calc:known")
    await feed(message="0")
    assert all("cycle_resume_date" not in e for e in (await state.get_data())["events"])


async def test_uncertain_miscarriage_does_not_enter_the_calculation(telegram):
    _, _, state, feed = telegram
    await _start_known(telegram)
    _, question = await feed(button="calc:miscarriage")
    assert "был ли плод уже сформирован" in question.text.lower()
    assert await state.get_state() == States.female_formed.state
    _, advice, _ = await feed(button="calc:uncertain")
    assert "специалист" in advice.text
    assert await state.get_state() == States.female_events.state
    assert (await state.get_data())["events"] == []
    await feed(button="calc:calculate")
    assert (await state.get_data())["totals"]["fajr"] == 888


async def test_old_remove_button_cannot_delete_a_second_event(telegram):
    _, _, state, feed = telegram
    await _start_known(telegram)
    await _add_birth(feed)
    menu, = await _add_birth(feed, "01.01.2015", "01.09.2015", "5")
    remove = next(b.callback_data for row in menu.reply_markup.inline_keyboard for b in row
                  if b.callback_data.startswith("calc:removeLast:"))
    await feed(button=remove)
    expired, = await feed(button=remove)
    assert isinstance(expired, AnswerCallbackQuery) and expired.show_alert
    events = (await state.get_data())["events"]
    assert len(events) == 1 and events[0]["date"] == date(2016, 7, 14)


async def test_all_entered_values_are_visible_even_in_a_long_menu(telegram):
    from datetime import timedelta

    _, _, state, feed = telegram
    await _start_known(telegram)
    await feed(button="calc:source")
    await feed(button="calc:sample")
    await feed(message="4 22 118")
    start = date(2015, 1, 1)
    events = [{"kind": "birth", "conception_date": start + timedelta(days=i),
               "date": start + timedelta(days=i + 10), "nifas_days": 0,
               "hayd_after": 4, "cycle_length_after": 28, "cycle_resume_date": start + timedelta(days=i + 11)}
              for i in range(0, 800, 16)]
    await state.update_data(events=events)
    await feed(button="calc:onTime")
    parts = await feed(message="12 0 0 0 0 2")
    assert len(parts) > 1 and all(len(p.text) <= 4096 for p in parts)
    assert all(not p.reply_markup for p in parts[:-1]) and parts[-1].reply_markup
    text = "\n".join(p.text for p in parts)
    assert t("calc.period", "ru", start="01.01.2015", end="30.05.2017") in text
    assert t("calc.sampleSummary", "ru", cycles=4, hayd=22, days=118) in text
    assert "Фаджр 12" in text and "Витр 2" in text
    assert all(e["date"].strftime("%d.%m.%Y") in text for e in events)
