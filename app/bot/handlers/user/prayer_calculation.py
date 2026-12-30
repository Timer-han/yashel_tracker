from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup
from aiogram.fsm.context import FSMContext
from aiogram.filters import Command
from datetime import date
import logging
from secrets import token_hex
from sqlite3 import Error as SQLiteError

from ...keyboards.user.main_menu import get_main_menu_keyboard
from ...keyboards.user.prayer_calc import (
    get_male_calculation_method_keyboard,
    get_female_calculation_method_keyboard,
    get_yes_no_keyboard,
    calculation_options,
    get_calculation_confirmation_keyboard,
    get_individual_prayer_input_keyboard
)
from ....core.database.models.prayer import MAX_PRAYER_COUNT
from ....core.database.repositories.prayer_repository import PrayerTotalsChanged
from ....core.services.calculation_service import CalculationService
from ....core.services.prayer_calculation import (
    REGULAR, CalculationError, Cycle, calculate_by_dates, from_missed_days, pregnancy_intervals,
    without_cycle_details,
)
from ....core.services.prayer_service import PrayerService
from ....core.services.user_service import UserService
from ....core.config import config
from ....core.i18n import menu_variants, t
from ...states.prayer_calculation import PrayerCalculationStates
from ...utils.date_utils import parse_date, format_date
from ...utils.callback_response import show_callback_result

logger = logging.getLogger(__name__)
router = Router()
calculation_service = CalculationService()
prayer_service = PrayerService()
user_service = UserService()

async def prepare_calculation_preview(
    telegram_id: int,
    state: FSMContext,
    totals: dict[str, int],
    heading: str = "",
    *,
    individual: bool = False,
    changed: bool = False,
) -> tuple[str, InlineKeyboardMarkup]:
    current = {p.prayer_type: p for p in await prayer_service.get_user_prayers(telegram_id)}
    lang = (await user_service.get_or_create_user(telegram_id)).language_code
    if individual:
        heading = t("calc.manualResult", lang)
    previous = {}
    progress = {}
    lines = []
    for prayer_type, new_total in totals.items():
        prayer = current.get(prayer_type)
        old_total = prayer.total_missed if prayer else 0
        completed = prayer.completed if prayer else 0
        previous[prayer_type] = old_total
        progress[prayer_type] = completed
        label = "prayers.preview" if completed else "prayers.previewNew"
        if old_total and not completed:
            label = "prayers.previewPrevious"
        lines.append(t(
            label, lang, name=t(f"prayers.{prayer_type}", lang), previous=old_total,
            total=new_total, completed=completed, remaining=max(0, new_total - completed),
        ))

    draft_id = token_hex(8)
    await state.set_data({
        "draft_id": draft_id,
        "totals": totals,
        "expected_totals": previous,
        "progress": progress,
        "lang": lang,
        "heading": heading,
        "individual": individual,
    })
    await state.set_state(PrayerCalculationStates.calculation_confirmation)
    intro = t("prayers.changed", lang) + "\n\n" if changed else ""
    text = "\n\n".join([intro + heading, t("calc.review", lang), "\n".join(lines)])
    if not individual:
        text += "\n\n" + t("prayers.safar_unchanged", lang)
    count = sum(progress.values())
    if count:
        text += "\n\n" + t("prayers.choice", lang, count=count)
    return text, get_calculation_confirmation_keyboard(draft_id, lang, has_progress=count > 0)


async def show_regular_calculation(
    message: Message, state: FSMContext, prayers: dict[str, int], heading: str,
) -> None:
    totals = {key: count for key, count in prayers.items() if not key.endswith("_safar")}
    lang = (await state.get_data()).get("lang", "ru")
    summary = heading + "\n" + t("calc.summaryTotal", lang, count=sum(totals.values()))
    text, keyboard = await prepare_calculation_preview(message.from_user.id, state, totals, summary)
    await message.answer(text, reply_markup=keyboard)


async def _show_saved_calculation(
    callback: CallbackQuery, state: FSMContext, lang: str, prayer_types: list[str],
) -> None:
    # Между сохранением и повторным нажатием могли появиться новые отметки.
    lines = [t("prayers.saved", lang)]
    try:
        current = await prayer_service.get_user_prayers(callback.from_user.id)
    except SQLiteError:
        logger.exception("Расчёт сохранён, но не удалось прочитать остатки")
    else:
        lines.append(t("prayers.remaining", lang))
        remaining = {item.prayer_type: item.remaining for item in current}
        for key in prayer_types:
            lines.append(f"{t('prayers.' + key, lang)} · {remaining.get(key, 0)}")
    if await show_callback_result(callback, "\n".join(lines), popup=t("prayers.savedShort", lang)):
        await state.clear()


@router.callback_query(F.data.startswith((
    "prayer_calc_save:", "prayer_calc_cancel:", "prayer_calc_reset:", "prayer_calc_confirm_reset:",
)))
async def confirm_calculation(callback: CallbackQuery, state: FSMContext):
    action, draft_id = callback.data.split(":", 1)
    draft = await state.get_data()
    current_state = await state.get_state()
    if current_state is None and draft.get("undelivered_save") == callback.data:
        # Повторный клик после обрыва связи показывает только уже сохранённый результат.
        await _show_saved_calculation(callback, state, draft["lang"], draft["prayer_types"])
        return
    if (
        current_state != PrayerCalculationStates.calculation_confirmation.state
        or draft.get("draft_id") != draft_id
    ):
        await callback.answer(t("calc.inactive", draft.get("lang", "ru")), show_alert=True)
        return

    lang = draft["lang"]
    if action == "prayer_calc_cancel":
        await state.clear()
        await show_callback_result(callback, t("prayers.cancelled", lang))
        return

    if action == "prayer_calc_reset" and not draft.get("confirm_reset") and any(draft["progress"].values()):
        # A new token binds confirmation to the exact counts in this warning.
        confirmation_id = token_hex(8)
        lines = [t("prayers.reset_warning", lang)]
        for key, count in draft["totals"].items():
            lines.append(t(
                "prayers.reset_line", lang, name=t(f"prayers.{key}", lang),
                completed=draft["progress"][key], remaining=count,
            ))
        await state.update_data(draft_id=confirmation_id, confirm_reset=True)
        if not await show_callback_result(
            callback, "\n".join(lines),
            reply_markup=get_calculation_confirmation_keyboard(confirmation_id, lang, confirm_reset=True),
        ):
            await state.set_data(draft)
        return

    reset = action == "prayer_calc_confirm_reset"
    if action not in ("prayer_calc_save", "prayer_calc_confirm_reset") or reset != draft.get("confirm_reset", False):
        await callback.answer(t("prayers.changed", lang), show_alert=True)
        return

    save = prayer_service.update_specific_prayers if draft["individual"] else prayer_service.set_user_prayers
    try:
        saved = await save(
            callback.from_user.id, draft["totals"], expected_totals=draft["expected_totals"],
            reset_completed_from=draft["progress"] if reset else None,
        )
    except PrayerTotalsChanged:
        text, keyboard = await prepare_calculation_preview(
            callback.from_user.id, state, draft["totals"], draft["heading"],
            individual=draft["individual"], changed=True,
        )
        if not await show_callback_result(callback, text, reply_markup=keyboard):
            await state.set_data(draft)
        return
    except SQLiteError:
        logger.exception("Не удалось сохранить расчёт намазов")
        await callback.answer(t("calc.saveError", lang), show_alert=True)
        return

    if not saved:
        await callback.answer(t("calc.profileError", lang), show_alert=True)
        return
    prayer_types = list(draft["totals"])
    await state.set_state(None)
    await state.set_data({"undelivered_save": callback.data, "prayer_types": prayer_types, "lang": lang})
    await _show_saved_calculation(callback, state, lang, prayer_types)


# ======================================
# НАЧАЛЬНЫЙ ОБРАБОТЧИК
# ======================================

@router.message(F.text.in_(menu_variants("menu.calculate_prayers")))
async def start_prayer_calculation(message: Message, state: FSMContext):
    """Начало расчета намазов"""
    await state.clear()
    
    user = await user_service.get_or_create_user(message.from_user.id)
    
    await state.update_data(lang=user.language_code)
    keyboard = get_male_calculation_method_keyboard if user.gender == "male" else get_female_calculation_method_keyboard
    await message.answer(t("calc.intro", user.language_code), reply_markup=keyboard(user.language_code))

    await state.set_state(PrayerCalculationStates.choosing_method)

# ====================================== 
# ОБРАБОТЧИКИ ДЛЯ МУЖЧИН
# ======================================

@router.callback_query(PrayerCalculationStates.choosing_method, F.data == "male_know_maturity")
async def male_know_maturity(callback: CallbackQuery, state: FSMContext):
    lang = (await state.get_data()).get("lang", "ru")
    await callback.answer()
    await callback.message.edit_text(t("calc.maleStart", lang) + "\n\n" + t("calc.date", lang))
    await state.set_state(PrayerCalculationStates.male_maturity_date_input)

@router.message(PrayerCalculationStates.male_maturity_date_input)
async def process_male_maturity_date(message: Message, state: FSMContext):
    """Обработка даты совершеннолетия мужчины"""
    lang = (await state.get_data()).get("lang", "ru")
    maturity_date = await _date_input(message, lang)
    if not maturity_date:
        return
    await state.update_data(maturity_date=maturity_date)
    await message.answer(_end_prompt(lang, male=True))
    await state.set_state(PrayerCalculationStates.male_prayer_start_date_input)

@router.message(PrayerCalculationStates.male_prayer_start_date_input)
async def process_male_prayer_start_date(message: Message, state: FSMContext):
    """Обработка даты начала намазов мужчины"""
    data = await state.get_data()
    maturity_date = data['maturity_date']
    
    lang = data.get("lang", "ru")
    prayer_start_date = await _date_input(message, lang, earliest=maturity_date)
    if not prayer_start_date:
        return

    # Рассчитываем намазы
    prayers_data = calculation_service.calculate_male_prayers_simple(maturity_date, prayer_start_date)
    
    await show_regular_calculation(
        message, state, prayers_data,
        t("calc.period", lang, start=format_date(maturity_date), end=format_date(prayer_start_date)),
    )

@router.callback_query(PrayerCalculationStates.choosing_method, F.data == "male_manual")
async def male_manual_input(callback: CallbackQuery, state: FSMContext):
    lang = (await state.get_data()).get("lang", "ru")
    await callback.answer()
    await callback.message.edit_text(t("calc.maleDays", lang) + "\n\n" + t("calc.daysInput", lang))
    await state.set_state(PrayerCalculationStates.manual_input_count)

@router.callback_query(PrayerCalculationStates.choosing_method, F.data == "male_learn")
async def male_learn_to_calculate(callback: CallbackQuery, state: FSMContext):
    """Обучение расчету для мужчины"""
    await callback.message.edit_text(
        "🎓 *Учимся считать намазы самостоятельно*\n\n"
        "Ты помнишь дату своего совершеннолетия?\n\n"
        "Напоминаем, что совершеннолетие по исламу наступает с первой поллюцией/эякуляцией\n",
        reply_markup=get_yes_no_keyboard("male_learn_remember_yes", "male_learn_remember_no"),
        parse_mode="MarkdownV2"
    )
    await state.set_state(PrayerCalculationStates.male_learning_remember_maturity)

@router.callback_query(PrayerCalculationStates.male_learning_remember_maturity, F.data.startswith("male_learn_remember_"))
async def process_male_learn_remember(callback: CallbackQuery, state: FSMContext):
    """Обработка ответа о памяти даты совершеннолетия"""
    remembers = callback.data == "male_learn_remember_yes"
    
    if not remembers:
        text = ("💡 *Напоминание:*\n\n"
                "Спроси у родных, раскопай архивы, вспомни события своего 12\\-15\\-летнего возраста\\.\n\n")
    else:
        text = ""
    
    # text += ("Ты знаешь дату, когда начал стабильно совершать 6 намазов в день?\n\n"
    #          "💡 Если не знаешь точно, возьми дату, в которой ты уже точно читал 6 намазов ежедневно\\.")
    
    await callback.message.edit_text(
        text,
        reply_markup=get_yes_no_keyboard("male_learn_know_start_yes", "male_learn_know_start_no"),
        parse_mode="MarkdownV2"
    )
    await state.set_state(PrayerCalculationStates.male_learning_know_prayer_start)

@router.callback_query(PrayerCalculationStates.male_learning_know_prayer_start, F.data.startswith("male_learn_know_start_"))
async def process_male_learn_prayer_start(callback: CallbackQuery, state: FSMContext):
    """Обработка знания даты начала намазов"""
    knows_start = callback.data == "male_learn_know_start_yes"
    
    if not knows_start:
        text = ("💡 *Напоминание:*\n\n"
                "Возьми дату, в которой ты уже точно читал 6 намазов в день\\.\n\n")
    else:
        text = ""
    
    text += ("🤔 Были ли ещё периоды, когда ты не читал намаз?\n\n"
             "Например: болезнь, путешествия, забывчивость и т\\.д\\.")
    
    await callback.message.edit_text(
        text,
        reply_markup=get_yes_no_keyboard("male_learn_breaks_yes", "male_learn_breaks_no"),
        parse_mode="MarkdownV2"
    )
    await state.set_state(PrayerCalculationStates.male_learning_had_breaks)

@router.callback_query(PrayerCalculationStates.male_learning_had_breaks, F.data == "male_learn_breaks_yes")
async def male_learn_had_breaks(callback: CallbackQuery, state: FSMContext):
    """У мужчины были перерывы в намазах"""
    await ask_male_total_days_input(callback, state)

@router.callback_query(PrayerCalculationStates.male_learning_had_breaks, F.data == "male_learn_breaks_no")
async def male_learn_no_breaks(callback: CallbackQuery, state: FSMContext):
    """У мужчины не было перерывов"""
    await ask_male_total_days_input(callback, state)

async def ask_male_total_days_input(callback_or_message, state: FSMContext, is_message=False):
    """Запрос общего количества пропущенных дней"""
    text = ("🧮 *Посчитай суммарное число пропущенных дней и введи его:*\n\n"
            "📝 Считай все дни от совершеннолетия до начала регулярных намазов \\+ дни дополнительных перерывов\n\n"
            "Например: 1825 \\(5 лет × 365 дней\\)")
    
    if is_message:
        await callback_or_message.answer(text, parse_mode="MarkdownV2")
    else:
        await callback_or_message.message.edit_text(text, parse_mode="MarkdownV2")
    
    await state.set_state(PrayerCalculationStates.male_learning_final_count_input)

@router.message(PrayerCalculationStates.male_learning_final_count_input)
async def process_male_total_days(message: Message, state: FSMContext):
    """Обработка общего количества пропущенных дней"""
    total_days, error = validate_number_input(message.text, min_val=0, max_val=MAX_PRAYER_COUNT)
    if error:
        lang = (await state.get_data()).get("lang", "ru")
        await message.answer(t("calc.tooLarge" if error == "large" else "calc.numberError", lang))
        return
    
    prayers_data = {key: int(total_days) for key in config.PRAYER_TYPES if not key.endswith("_safar")}
    await show_regular_calculation(message, state, prayers_data, t("calc.daysResult", (await state.get_data()).get("lang", "ru"), days=total_days))

@router.message(PrayerCalculationStates.manual_input_count)
async def process_manual_count_input(message: Message, state: FSMContext):
    """Обработка ручного ввода количества намазов"""
    total_count, error = validate_number_input(message.text, min_val=0, max_val=MAX_PRAYER_COUNT)
    if error:
        lang = (await state.get_data()).get("lang", "ru")
        await message.answer(t("calc.tooLarge" if error == "large" else "calc.numberError", lang))
        return
    
    lang = (await state.get_data()).get("lang", "ru")
    await show_regular_calculation(message, state, from_missed_days(total_count), t("calc.daysResult", lang, days=total_count))

# ======================================
# ОБРАБОТЧИКИ ДЛЯ ЖЕНЩИН
# ======================================

@router.callback_query(PrayerCalculationStates.choosing_method, F.data == "female_manual")
async def female_manual_input(callback: CallbackQuery, state: FSMContext):
    lang = (await state.get_data()).get("lang", "ru")
    await callback.answer()
    await callback.message.edit_text(t("calc.daysHint", lang) + "\n\n" + t("calc.daysInput", lang))
    await state.set_state(PrayerCalculationStates.manual_input_count)


@router.callback_query(PrayerCalculationStates.choosing_method, F.data.in_({"female_know_maturity", "female_no_maturity"}))
async def start_female_detailed_calculation(callback: CallbackQuery, state: FSMContext):
    lang = (await state.get_data()).get("lang", "ru")
    await callback.answer()
    await callback.message.edit_text("\n\n".join(t("calc." + key, lang) for key in ("start", "date", "periodHint")))
    await state.set_state(PrayerCalculationStates.female_maturity_date_input)


def _end_prompt(lang: str, *, male: bool = False) -> str:
    question = t("calc.maleEnd" if male else "calc.end", lang)
    return question + " " + t("calc.dateExample", lang) + "\n\n" + t("calc.rangeHint", lang)


async def _date_input(message: Message, lang: str, earliest=None, latest=None):
    day = parse_date(message.text or "")
    if day and day > date.today():
        await message.answer(t("calc.future_date", lang))
        return None
    if not day:
        await message.answer(t("calc.dateInvalid", lang) + " " + t("calc.date", lang))
        return None
    if earliest and day < earliest:
        await message.answer(t("calc.dateEarly", lang, day=format_date(earliest)))
        return None
    if latest and day > latest:
        await message.answer(t("calc.dateLate", lang, day=format_date(latest)))
        return None
    return day


@router.message(PrayerCalculationStates.female_maturity_date_input)
async def process_female_maturity_date(message: Message, state: FSMContext):
    lang = (await state.get_data())["lang"]
    if day := await _date_input(message, lang):
        await state.update_data(maturity_date=day, events=[])
        await message.answer(_end_prompt(lang))
        await state.set_state(PrayerCalculationStates.female_prayer_start_date_input)


async def _options(state: FSMContext, lang: str, *options: str) -> InlineKeyboardMarkup:
    # Повторный клик в старом сообщении не должен менять текущий черновик.
    token = token_hex(8)
    await state.update_data(option_token=token)
    return calculation_options(lang, *options, token=token)


async def _expired_option(callback: CallbackQuery, state: FSMContext) -> bool:
    data = await state.get_data()
    return callback.data.split(":")[2:] != [data.get("option_token")]


@router.callback_query(F.data.startswith("calc:"), _expired_option)
async def ignore_expired_option(callback: CallbackQuery, state: FSMContext):
    lang = (await state.get_data()).get("lang", "ru")
    await callback.answer(t("calc.expired", lang), show_alert=True)


async def _ask_method(message: Message, state: FSMContext, lang: str):
    await state.set_state(PrayerCalculationStates.female_method)
    await message.answer(t("calc.source", lang), reply_markup=await _options(
        state, lang, "known", "regular", "irregular", "sample",
    ))


@router.message(PrayerCalculationStates.female_prayer_start_date_input)
async def process_female_prayer_start_date(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data.get("lang", "ru")
    day = await _date_input(message, lang, earliest=data["maturity_date"])
    if day:
        await state.update_data(prayer_start_date=day, lang=lang, events=data.get("events", []))
        await _ask_method(message, state, lang)


@router.callback_query(PrayerCalculationStates.female_method,
                       F.data.startswith(("calc:regular:", "calc:irregular:", "calc:sample:", "calc:known:")))
async def choose_hayd_method(callback: CallbackQuery, state: FSMContext):
    lang = (await state.get_data())["lang"]
    method = callback.data.split(":")[1]
    await callback.answer()
    await state.update_data(method=method)
    await state.set_state(PrayerCalculationStates.female_cycle_input)
    await callback.message.edit_text(_cycle_prompt(method, lang))


def _cycle_prompt(method: str, lang: str) -> str:
    if method in ("known", "sample"):
        return t("calc.total" if method == "known" else "calc.sampleInput", lang)
    parts = [t("calc.lengthHint", lang)]
    if method == "irregular":
        parts.append(t("calc.averageHint", lang))
    parts.append(t("calc.cycleInput", lang))
    return "\n\n".join(parts)


def _read_cycle(text: str, method: str) -> dict:
    fields = text.replace(",", ".").split()
    if method == "known":
        if len(fields) != 1 or not fields[0].isdecimal():
            raise CalculationError("hayd_total")
        return {"use_total": True, "total_hayd_days": int(fields[0])}
    if method == "sample":
        cycles, hayd, days = map(int, fields)
        values = {"sample": {"cycles": cycles, "hayd_days": hayd, "days": days}}
    else:
        if len(fields) not in (1, 2):
            raise CalculationError("cycle")
        values = {"average_hayd": float(fields[0])}
        if len(fields) == 2:
            values["cycle_length"] = float(fields[1])
    Cycle.read(values, method == "regular")
    return values


@router.message(PrayerCalculationStates.female_cycle_input)
async def input_cycle(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data["lang"]
    try:
        hayd = _read_cycle(message.text or "", data["method"])
        if hayd.get("total_hayd_days", 0) > (data["prayer_start_date"] - data["maturity_date"]).days:
            raise CalculationError("hayd_total")
    except (ValueError, OverflowError):
        if data["method"] == "known":
            await message.answer(t("calc.hayd_total", lang))
        else:
            example = "calc.sampleInput" if data["method"] == "sample" else "calc.cycleInput"
            await message.answer(t("calc.cycle", lang) + "\n\n" + t(example, lang))
        return
    events = data.get("events", [])
    was_known = data.get("hayd_data", {}).get("use_total", False)
    await state.update_data(hayd_data=hayd, regular_cycle=data["method"] == "regular")
    if data["method"] == "known":
        await state.update_data(events=[without_cycle_details(e) for e in events])
    elif was_known:
        # Идём по датам, сохраняя исходный порядок добавления для удаления.
        pending = [i for i, event in sorted(enumerate(events), key=lambda pair: pair[1]["date"])
                   if _needs_followup(event, data["prayer_start_date"])]
        if pending:
            await state.update_data(pending_events=pending)
            await _ask_resume(message, state, events[pending[0]], lang)
            return
    await _event_menu(message, state)


def _needs_followup(event: dict, end: date) -> bool:
    return event["date"].toordinal() + event["nifas_days"] < end.toordinal()


async def _ask_resume(message: Message, state: FSMContext, event: dict, lang: str):
    await state.update_data(event=event)
    await state.set_state(PrayerCalculationStates.female_resume)
    heading = t("calc." + event["kind"], lang) + " · " + format_date(event["date"])
    end = (await state.get_data())["prayer_start_date"]
    await message.answer(heading + "\n" + t("calc.resumeInput", lang, end=format_date(end)),
                         reply_markup=await _options(state, lang, "skip"))


def _number(value: float, lang: str) -> str:
    text = f"{value:g}"
    return text if lang == "en" else text.replace(".", ",")


def _cycle_summary(lang: str, hayd: float, length: float) -> str:
    return t("calc.cycleSummary", lang, hayd=_number(hayd, lang), length=_number(length, lang))


async def _event_menu(message: Message, state: FSMContext, error: str = ""):
    data = await state.get_data()
    lang = data.get("lang", "ru")
    lines = [
        t("calc.events", lang),
        t("calc.period", lang, start=format_date(data["maturity_date"]), end=format_date(data["prayer_start_date"])),
    ]
    hayd = data.get("hayd_data", {})
    method = data.get("method")
    if method == "known":
        lines.append(t("calc.haydSummary", lang, hayd=hayd["total_hayd_days"]))
    elif method == "sample":
        sample = hayd["sample"]
        lines.append(t("calc.sampleSummary", lang, cycles=sample["cycles"], hayd=sample["hayd_days"], days=sample["days"]))
    elif method:
        if "cycle_length" in hayd:
            lines.append(_cycle_summary(lang, hayd["average_hayd"], hayd["cycle_length"]))
        else:
            lines.append(t("calc.formattedCycle", lang, hayd=_number(hayd["average_hayd"], lang))
                         + " " + t("calc.assumed", lang))
    options = ["birth", "miscarriage", "menopause", "onTime", "source"]
    if data.get("events"):
        options.append("removeLast")
        for event in data["events"]:
            line = t("calc.eventSummary", lang, kind=t("calc." + event["kind"], lang),
                     start=format_date(event["conception_date"]), end=format_date(event["date"]), days=event["nifas_days"])
            resume = event.get("cycle_resume_date")
            if resume:
                line += "\n" + (t("calc.absent", lang) if resume == data["prayer_start_date"]
                                else t("calc.returned", lang, day=format_date(resume)))
            if event.get("hayd_after") is not None:
                line += "\n" + _cycle_summary(lang, event["hayd_after"], event["cycle_length_after"])
            lines.append(line)
    if data.get("menopause_date"):
        lines.append(t("calc.menopauseSummary", lang, day=format_date(data["menopause_date"])))
        options.append("clearMenopause")
    if data.get("on_time"):
        lines.append(t("calc.onTime", lang) + "\n" + " · ".join(
            f"{t('prayers.' + key, lang)} {data['on_time'].get(key, 0)}" for key in REGULAR
        ))
    if not data.get("events"):
        lines.append(t("calc.eventsHint", lang))
    lines.append(t("calc.eventsNext", lang))
    if error:
        lines.insert(0, t("calc." + error, lang))
    await state.set_state(PrayerCalculationStates.female_events)
    # Telegram ограничивает длину сообщения. Сохраняем каждое событие целиком.
    chunk = ""
    for line in lines:
        if len(chunk) + len(line) + 2 > 3800:
            await message.answer(chunk)
            chunk = ""
        chunk = f"{chunk}\n\n{line}" if chunk else line
    await message.answer(chunk, reply_markup=await _options(state, lang, *options, "calculate"))


@router.callback_query(PrayerCalculationStates.female_events, F.data.startswith("calc:"))
async def choose_event(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    lang = data["lang"]
    option = callback.data.split(":")[1]
    await callback.answer()
    message = callback.message
    if option == "calculate":
        await perform_female_calculation(message, state, data["prayer_start_date"], telegram_id=callback.from_user.id)
        return
    if option == "source":
        await _ask_method(message, state, lang)
        return
    if option == "removeLast" and data["events"]:
        await state.update_data(events=data["events"][:-1])
        await _event_menu(message, state)
        return
    if option == "clearMenopause":
        await state.update_data(menopause_date=None)
        await _event_menu(message, state)
        return
    if option == "miscarriage":
        await state.set_state(PrayerCalculationStates.female_formed)
        await message.edit_text(t("calc.formed", lang),
                                reply_markup=await _options(state, lang, "yes", "uncertain"))
        return
    if option == "birth":
        await state.update_data(event={"kind": option})
        await state.set_state(PrayerCalculationStates.female_conception)
        text = t("calc.conception", lang) + " " + t("calc.date", lang)
    elif option == "menopause":
        await state.set_state(PrayerCalculationStates.female_menopause_date_input)
        text = t("calc.menopauseDate", lang) + " " + t("calc.date", lang)
    elif option == "onTime":
        await state.set_state(PrayerCalculationStates.female_on_time)
        text = t("calc.onTimeHint", lang) + "\n\n" + _on_time_prompt(lang)
    else:
        return
    await message.edit_text(text)


@router.callback_query(PrayerCalculationStates.female_formed, F.data.startswith(("calc:yes:", "calc:uncertain:")))
async def confirm_miscarriage(callback: CallbackQuery, state: FSMContext):
    lang = (await state.get_data())["lang"]
    await callback.answer()
    if callback.data.startswith("calc:uncertain:"):
        await callback.message.edit_text(t("calc.uncertainHint", lang))
        await _event_menu(callback.message, state)
        return
    await state.update_data(event={"kind": "miscarriage"})
    await state.set_state(PrayerCalculationStates.female_conception)
    await callback.message.edit_text(t("calc.conception", lang) + " " + t("calc.date", lang))


@router.message(PrayerCalculationStates.female_conception)
async def input_conception(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data["lang"]
    day = await _date_input(message, lang)
    if not day:
        return
    if day >= data["prayer_start_date"]:
        await message.answer(t("calc.conception_range", lang))
        return
    await state.update_data(event={**data["event"], "conception_date": day})
    await state.set_state(PrayerCalculationStates.female_event_date)
    question = "calc.birthDate" if data["event"]["kind"] == "birth" else "calc.lossDate"
    await message.answer(t(question, lang) + " " + t("calc.date", lang))


@router.message(PrayerCalculationStates.female_event_date)
async def input_event_date(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data["lang"]
    day = await _date_input(message, lang)
    if not day:
        return
    if day <= data["event"]["conception_date"]:
        await message.answer(t("calc.event_dates", lang))
        return
    await state.update_data(event={**data["event"], "date": day})
    await state.set_state(PrayerCalculationStates.female_nifas)
    await message.answer(t("calc.nifas", lang) + "\n\n" + t("calc.nifasHint", lang))


async def _finish_event(message: Message, state: FSMContext, event: dict):
    data = await state.get_data()
    events = list(data["events"])
    pending = data.get("pending_events", [])
    if pending:
        events[pending[0]] = event
    elif event not in events:
        events.append(event)
    try:
        pregnancy_intervals(events, period_end=data["prayer_start_date"].toordinal())
    except CalculationError as exc:
        await _event_menu(message, state, str(exc))
        return
    pending = pending[1:]
    await state.update_data(events=events, pending_events=pending)
    if pending:
        await _ask_resume(message, state, events[pending[0]], data["lang"])
    else:
        await _event_menu(message, state)


@router.message(PrayerCalculationStates.female_nifas)
async def input_nifas(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data["lang"]
    n, error = validate_number_input(message.text, min_val=0, max_val=config.NIFAS_MAX_DAYS)
    if error:
        await message.answer(t("calc.nifas", lang))
        return
    event = {**data["event"], "nifas_days": n}
    if data["hayd_data"].get("use_total") or not _needs_followup(event, data["prayer_start_date"]):
        await _finish_event(message, state, event)
        return
    await _ask_resume(message, state, event, lang)


@router.callback_query(PrayerCalculationStates.female_resume, F.data.startswith("calc:skip:"))
@router.message(PrayerCalculationStates.female_resume)
async def input_resume(update: CallbackQuery | Message, state: FSMContext):
    data = await state.get_data()
    lang = data["lang"]
    event = data["event"]
    if isinstance(update, CallbackQuery):
        await update.answer()
        message = update.message
    else:
        message = update
        day = await _date_input(message, lang, latest=data["prayer_start_date"])
        if not day:
            return
        if day.toordinal() < event["date"].toordinal() + event["nifas_days"]:
            await message.answer(t("calc.resumeError", lang))
            return
        event = {**event, "cycle_resume_date": day}
        if day == data["prayer_start_date"]:
            await _finish_event(message, state, event)
            return
    await state.update_data(event=event)
    await state.set_state(PrayerCalculationStates.female_cycle_after)
    await message.answer(t("calc.newCycle", lang), reply_markup=await _options(state, lang, "keepCycle"))


@router.callback_query(PrayerCalculationStates.female_cycle_after, F.data.startswith("calc:keepCycle:"))
@router.message(PrayerCalculationStates.female_cycle_after)
async def input_cycle_after(update: CallbackQuery | Message, state: FSMContext):
    data = await state.get_data()
    event = data["event"]
    if isinstance(update, CallbackQuery):
        await update.answer()
        message = update.message
    else:
        message = update
        try:
            values = _read_cycle(message.text or "", "irregular")
            if "cycle_length" not in values:
                raise CalculationError("cycle")
        except (ValueError, OverflowError):
            await message.answer(t("calc.cycle", data["lang"]) + "\n\n" + t("calc.newCycle", data["lang"]))
            return
        event = {**event, "hayd_after": values["average_hayd"], "cycle_length_after": values["cycle_length"]}
    await _finish_event(message, state, event)


@router.message(PrayerCalculationStates.female_menopause_date_input)
async def input_menopause(message: Message, state: FSMContext):
    data = await state.get_data()
    day = await _date_input(message, data["lang"])
    if day:
        await state.update_data(menopause_date=day)
        await _event_menu(message, state)


def _on_time_prompt(lang: str) -> str:
    order = ", ".join(t(f"prayers.{key}", lang) for key in REGULAR)
    return t("calc.onTimeInput", lang, order=order)


@router.message(PrayerCalculationStates.female_on_time)
async def input_on_time(message: Message, state: FSMContext):
    data = await state.get_data()
    try:
        amounts = [int(s) for s in (message.text or "").split()]
        if len(amounts) != len(REGULAR) or not all(0 <= n <= (data["prayer_start_date"] - data["maturity_date"]).days
                                                   for n in amounts):
            raise ValueError
    except ValueError:
        lang = data["lang"]
        days = (data["prayer_start_date"] - data["maturity_date"]).days
        await message.answer(t("calc.confirmOnTime", lang, days=days) + "\n\n" + _on_time_prompt(lang))
        return
    await state.update_data(on_time=dict(zip(REGULAR, amounts)))
    await _event_menu(message, state)


async def perform_female_calculation(message: Message, state: FSMContext, prayer_start_date: date,
                                     *, telegram_id: int | None = None):
    data = await state.get_data()
    lang = data.get("lang", "ru")
    events = data.get("events", [])
    hayd_data = data.get("hayd_data")
    if hayd_data is None:
        # Старые черновики могли содержать явно введённый ноль.
        total = data.get("total_hayd_days")
        hayd_data = ({"use_total": True, "total_hayd_days": total} if total is not None
                     else {"average_hayd": data.get("hayd_average_days")})
    try:
        result = calculate_by_dates(
            data["maturity_date"], prayer_start_date, data.get("regular_cycle", False), hayd_data,
            births_data=([e for e in events if e["kind"] == "birth"] if "events" in data else data.get("births_data")),
            miscarriages_data=([e for e in events if e["kind"] == "miscarriage"]
                               if "events" in data else data.get("miscarriages_data")), menopause_date=data.get("menopause_date"),
            on_time=data.get("on_time"),
        )
    except CalculationError as exc:
        key = {"resume": "resumeError", "date_order": "invalid"}.get(str(exc), str(exc))
        await _event_menu(message, state, key)
        return
    lines = [
        t("calc.estimate" if result.estimated else "calc.recorded", lang),
        t("calc.period", lang, start=format_date(data["maturity_date"]), end=format_date(prayer_start_date)),
        t("calc.summary", lang, days=result.period_days, nifas=result.nifas_days, hayd=result.hayd_days,
          base=result.period_days - result.nifas_days - result.hayd_days),
    ]
    if result.estimated:
        lines.append(t("calc.eligible", lang, days=result.eligible_days))
    if result.used_default_cycle:
        lines.append(t("calc.assumed", lang))
    totals = {k: result.counts[k] for k in REGULAR}
    lines.append("\n" + t("calc.warning", lang))
    uniform = len(set(totals.values())) == 1
    for key, amount in totals.items():
        label = t("calc.each" if uniform else "prayers." + key, lang)
        extra = result.reserve[key]
        lines.append(label + " · " + t("calc.perType", lang, timely=result.on_time.get(key, 0),
                                      before=amount - extra, extra=extra, after=amount))
        if uniform:
            break
    final = sum(totals.values())
    extra = sum(result.reserve.values())
    lines.append("\n" + t("calc.allSix", lang) + " · " + t("calc.reserve", lang, before=final - extra, extra=extra, after=final))
    text, keyboard = await prepare_calculation_preview(
        telegram_id or message.from_user.id, state, totals, "\n".join(lines),
    )
    await message.answer(text, reply_markup=keyboard)


# ======================================
# ОБРАБОТЧИКИ РУЧНОГО ВВОДА НАМАЗОВ
# ======================================

# Обработчик для выбора индивидуального ввода
@router.callback_query(PrayerCalculationStates.choosing_method, F.data == "manual_individual")
async def start_individual_input(callback: CallbackQuery, state: FSMContext):
    """Начало индивидуального ввода намазов"""
    lang = (await state.get_data()).get("lang", "ru")
    await state.update_data(individual_prayers={})
    if await show_callback_result(
        callback, t("calc.individual", lang), reply_markup=get_individual_prayer_input_keyboard(lang=lang),
    ):
        await state.set_state(PrayerCalculationStates.manual_input_individual)

@router.callback_query(PrayerCalculationStates.manual_input_individual, F.data.startswith("input_individual_"))
async def select_prayer_for_input(callback: CallbackQuery, state: FSMContext):
    """Выбор намаза для ввода"""
    prayer_type = callback.data.split("_", 2)[2]  # input_individual_fajr -> fajr
    if prayer_type not in config.PRAYER_TYPES:
        await callback.answer()
        return
    data = await state.get_data()
    lang = data.get("lang", "ru")
    prayer = await prayer_service.prayer_repo.get_prayer(callback.from_user.id, prayer_type)
    prompt = t(f"prayers.{prayer_type}", lang)
    if prayer_type in data.get("individual_prayers", {}):
        prompt += "\n" + t("calc.draftCount", lang, count=data["individual_prayers"][prayer_type])
    prompt += "\n\n" + t("calc.prompt", lang)
    if prayer and prayer.completed > 0:
        prompt += "\n\n" + t("calc.manualHint", lang, count=prayer.completed)
    if await show_callback_result(callback, prompt):
        await state.update_data(current_prayer_type=prayer_type)
        await state.set_state(getattr(PrayerCalculationStates, f"manual_input_{prayer_type}"))

# Обработчики для каждого типа намаза
@router.message(PrayerCalculationStates.manual_input_fajr)
@router.message(PrayerCalculationStates.manual_input_zuhr)
@router.message(PrayerCalculationStates.manual_input_asr)
@router.message(PrayerCalculationStates.manual_input_maghrib)
@router.message(PrayerCalculationStates.manual_input_isha)
@router.message(PrayerCalculationStates.manual_input_witr)
@router.message(PrayerCalculationStates.manual_input_zuhr_safar)
@router.message(PrayerCalculationStates.manual_input_asr_safar)
@router.message(PrayerCalculationStates.manual_input_isha_safar)
async def process_individual_prayer_input(message: Message, state: FSMContext):
    """Обработка ввода количества для конкретного намаза"""
    data = await state.get_data()
    prayer_type = data['current_prayer_type']
    
    count, error = validate_number_input(message.text, min_val=0, max_val=MAX_PRAYER_COUNT)
    if error:
        lang = (await state.get_data()).get("lang", "ru")
        await message.answer(t("calc.tooLarge" if error == "large" else "calc.numberError", lang))
        return
    
    # Сохраняем количество
    individual_prayers = data.get('individual_prayers', {})
    individual_prayers[prayer_type] = int(count)
    await state.update_data(individual_prayers=individual_prayers)
    
    lang = data.get("lang", "ru")
    await message.answer(
        t("calc.draft", lang, name=t(f"prayers.{prayer_type}", lang), count=count),
        reply_markup=get_individual_prayer_input_keyboard(individual_prayers, lang),
    )
    await state.set_state(PrayerCalculationStates.manual_input_individual)

@router.callback_query(PrayerCalculationStates.manual_input_individual, F.data == "finish_individual_input")
async def finish_individual_input(callback: CallbackQuery, state: FSMContext):
    """Завершение индивидуального ввода"""
    data = await state.get_data()
    individual_prayers = data.get('individual_prayers', {})
    
    if not individual_prayers:
        await callback.message.edit_text(t("calc.emptyManual", data.get("lang", "ru")))
        await state.clear()
        return
    
    text, keyboard = await prepare_calculation_preview(
        callback.from_user.id, state, individual_prayers, individual=True,
    )
    if not await show_callback_result(callback, text, reply_markup=keyboard):
        await state.set_data(data)
        await state.set_state(PrayerCalculationStates.manual_input_individual)

# ======================================
# СЛУЖЕБНЫЕ ФУНКЦИИ
# ======================================

def validate_number_input(text: str, min_val: int, max_val: int) -> tuple[int | None, str]:
    try:
        value = int(text)
    except (ValueError, TypeError):
        return None, "invalid"
    if value < min_val:
        return None, "invalid"
    if value > max_val:
        return None, "large"
    return value, ""


# Обработчик отмены для всех состояний
@router.message(Command("cancel"))
async def cancel_prayer_calculation(message: Message, state: FSMContext):
    """Отмена расчета намазов"""
    current_state = await state.get_state()
    if current_state and current_state.startswith("PrayerCalculationStates"):
        await state.clear()
        await message.answer(
            "❌ Расчет намазов отменен\.",
            reply_markup=get_main_menu_keyboard(),
            parse_mode="MarkdownV2"
        )
