from datetime import date, timedelta, timezone

from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.fsm.context import FSMContext

from ...keyboards.user.fasting import (
    get_fasting_keyboard, day_callback, day_type, day_confirmation, past_month, plan_caption, today_caption,
    get_fasting_history_keyboard,
    get_fasting_reset_keyboard,
    get_fasting_calculation_method_keyboard,
    get_female_fasting_calculation_method_keyboard,
    get_fasting_confirmation_keyboard
)
from ....core.calendar_edit import CalendarEdit
from ....core.database.repositories.calendar_repository import fasting_calendar
from ....core.database.repositories.fasting_repository import (
    FastingChange, FastingConflict, FastingRepository,
)
from ...utils.callback_response import send_result_message, show_callback_result
from ....core.services.fasting_calculation_service import FastingCalculationService
from ....core.services.user_service import UserService
from ...states.fasting import FastingStates
from ....core.config import config, escape_markdown
from ....core.i18n import menu_variants, t
from ...utils.date_utils import parse_date, format_date

router = Router()
fasting_calc_service = FastingCalculationService()
user_service = UserService()
fasting_repo = FastingRepository()
HISTORY_PAGE_SIZE = 5
MOSCOW = timezone(timedelta(hours=3))


@router.message(F.text.in_(menu_variants("menu.fasting")))
async def show_fasting_menu(message: Message, state: FSMContext):
    """Показ меню постов"""
    await state.clear()
    
    user = await user_service.get_or_create_user(message.from_user.id)
    
    if not user.is_registered:
        await message.answer(
            "📊 Сначала пройди регистрацию для работы с постами\.\n"
            "Используй команду /start",
            parse_mode="MarkdownV2"
        )
        return
    
    if message.chat.type != ChatType.PRIVATE:
        return await message.answer(t("fasting.private", user.language_code))
    calendar = await fasting_calendar(user.telegram_id)
    await message.answer(
        fasting_menu_text(user, calendar),
        reply_markup=get_fasting_keyboard(user.language_code, calendar),
        parse_mode="MarkdownV2",
    )


def fasting_menu_text(user, calendar) -> str:
    missed_days = calendar["totals"]["fasting_missed_days"]
    completed_days = calendar["totals"]["fasting_completed_days"]
    remaining_days = max(0, missed_days - completed_days)

    lang = user.language_code
    stats_text = (
        f"{t('menu.fasting', lang)}\n\n"
        f"📝 {t('fasting.missedLabel', lang)}: *{missed_days}*\n"
        f"✅ {t('fasting.completedLabel', lang)}: *{completed_days}*\n"
        f"⏳ {t('fasting.leftLabel', lang)}: *{remaining_days}*"
    )
    if missed_days > 0:
        progress = min(100, completed_days / missed_days * 100)
        filled = int(progress / 10)
        bar = "▓" * filled + "░" * (10 - filled)
        stats_text += escape_markdown(f"\n\n📊 [{bar}] {progress:.1f}%")
    context = today_caption(calendar, lang)
    return stats_text + ("\n\n" + escape_markdown(context) if context else "")


@router.callback_query(F.data == "fast_calculate")
async def start_fast_calculation(callback: CallbackQuery, state: FSMContext):
    """Начало расчета постов - выбор метода"""
    user = await user_service.get_or_create_user(callback.from_user.id)
    
    if not user.is_registered:
        await callback.answer("❌ Сначала пройди регистрацию", show_alert=True)
        return
    
    # if user.gender == 'male':
    #     reply_markup = get_fasting_calculation_method_keyboard()
    # else:
    #     reply_markup = get_female_fasting_calculation_method_keyboard()
        
    reply_markup = get_fasting_calculation_method_keyboard()
    
    await callback.message.edit_text(
        "🔢 *Расчет пропущенных постов*\n\n"
        "Выбери способ расчета:",
        reply_markup=reply_markup,
        parse_mode="MarkdownV2"
    )
    await state.set_state(FastingStates.choosing_method)

# @router.callback_query(FastingStates.choosing_method, F.data == "fast_calc_from_age")
# async def calc_fasts_from_age(callback: CallbackQuery, state: FSMContext):
#     """Расчет постов от совершеннолетия"""
#     await callback.message.edit_text(
#         "📅 *Расчет от совершеннолетия*\n\n"
#         "Этот метод рассчитает посты от возраста совершеннолетия до даты, "
#         "когда вы начали регулярно соблюдать посты Рамадана.\n\n"
#         "Введите дату, когда вы начали регулярно соблюдать посты в формате ДД.ММ.ГГГГ:\n"
#         "Например: 01.05.2020"
#     )
#     await state.set_state(FastingStates.waiting_for_fast_start_date)

# @router.message(FastingStates.waiting_for_fast_start_date)
# async def process_fast_start_date(message: Message, state: FSMContext):
#     """Обработка даты начала соблюдения постов (от совершеннолетия)"""
#     fast_start_date = parse_date(message.text)
#     if not fast_start_date:
#         await message.answer("❌ Неверный формат даты. Используйте формат ДД.ММ.ГГГГ")
#         return
    
#     user = await user_service.get_or_create_user(message.from_user.id)
    
#     if not user.birth_date:
#         await message.answer("❌ Для этого расчета нужна дата рождения. Проверьте регистрацию.")
#         return
    
#     # Рассчитываем посты
#     result = fasting_calc_service.calculate_fasts_from_age(
#         birth_date=user.birth_date,
#         fast_start_date=fast_start_date,
#         gender=user.gender or 'male',
#         hayd_average_days=user.hayd_average_days,
#         childbirth_data=user.get_childbirth_info()
#     )
    
#     await _show_calculation_result(message, result, state, fast_start_date)

@router.callback_query(FastingStates.choosing_method, F.data == "fast_calc_years")
async def calc_fasts_between_dates(callback: CallbackQuery, state: FSMContext):
    """Расчет постов за года"""
    # user = await user_service.get_or_create_user(callback.from_user.id)
    # if user.gender == 'female':
    #     await callback.answer(
    #         "❌ Для женщин этот метод не подходит.\n"
    #         "Используйте другой метод расчета постов.",
    #         reply_markup=get_female_fasting_calculation_method_keyboard()
    #     )

    user = await user_service.get_or_create_user(callback.from_user.id)
    
    if user.gender == 'male':
        await callback.message.edit_text(
            "📅 *Сколько лет постов ты пропустил\?*\n\n"
            "Введи полное число пропущенных лет с момента совершеннолетия по Исламу до начала соблюдения постов\.\n\n"
            "P\.S\. Дальше ты сможешь самостоятельно прибавить дни, если в этом будет необходимость\.",
            parse_mode='MarkdownV2'
        )
    else:
        await callback.message.edit_text(
            "📅 *Расчёт между датами*\n\n"
            "Сколько лет постов ты пропустила\?\n",
            parse_mode='MarkdownV2'
        )
    await state.set_state(FastingStates.waiting_for_fast_year_count)

# @router.message(FastingStates.waiting_for_fast_period_start)
# async def process_fast_period_start(message: Message, state: FSMContext):
#     """Обработка начальной даты периода постов"""
#     start_date = parse_date(message.text)
#     if not start_date:
#         await message.answer("❌ Неверный формат даты. Используйте формат ДД.ММ.ГГГГ")
#         return
    
#     await state.update_data(fast_period_start=start_date)
    
#     await message.answer(
#         "📅 Введите конечную дату (по какую дату считать пропущенные посты) в формате ДД.ММ.ГГГГ:\n"
#         "Например: 01.06.2020"
#     )
#     await state.set_state(FastingStates.waiting_for_fast_period_end)

# @router.message(FastingStates.waiting_for_fast_period_end)
# async def process_fast_period_end(message: Message, state: FSMContext):
#     """Обработка конечной даты периода постов"""
#     end_date = parse_date(message.text)
#     if not end_date:
#         await message.answer("❌ Неверный формат даты. Используйте формат ДД.ММ.ГГГГ")
#         return
    
#     data = await state.get_data()
#     start_date = data['fast_period_start']
    
#     if end_date <= start_date:
#         await message.answer("❌ Конечная дата должна быть больше начальной даты.")
#         return
    
#     user = await user_service.get_or_create_user(message.from_user.id)
    
#     # Рассчитываем посты между датами
#     result = fasting_calc_service.calculate_fasts_between_dates(
#         start_date=start_date,
#         end_date=end_date,
#         gender=user.gender or 'male',
#         hayd_average_days=user.hayd_average_days,
#         childbirth_data=user.get_childbirth_info()
#     )
    
#     await _show_calculation_result(message, result, state, end_date, start_date)
    
@router.message(FastingStates.waiting_for_fast_year_count)
async def process_fast_period_end(message: Message, state: FSMContext):
    """Обработка пропущенных"""
    
    try:
        years = int(message.text.strip())
        if years < 0:
            await message.answer("❌ Количество лет не может быть отрицательным\.", parse_mode="MarkdownV2")
            return
    except ValueError:
        await message.answer("❌ Пожалуйста, введите число\.", parse_mode="MarkdownV2")
        return

    
    user = await user_service.get_or_create_user(message.from_user.id)
    
    # Рассчитываем посты между датами
    result = fasting_calc_service.calculate_fasts_by_years(years=years)
    
    await _show_calculation_result(message, result, state, method='years')

@router.callback_query(FastingStates.choosing_method, F.data == "fast_calc_manual")
async def calc_fasts_manual(callback: CallbackQuery, state: FSMContext):
    """Ручной ввод количества постов"""
    await callback.message.edit_text(
        "✋ *Ручной ввод количества*\n\n"
        "Введите количество пропущенных дней поста:\n\n"
        "Например: 120",
        parse_mode='MarkdownV2'
    )
    await state.set_state(FastingStates.waiting_for_manual_days)

@router.message(FastingStates.waiting_for_manual_days)
async def process_manual_fast_days(message: Message, state: FSMContext):
    """Обработка ручного ввода дней поста"""
    try:
        days = int(message.text)
        if days < 0:
            await message.answer("❌ Количество не может быть отрицательным\.", parse_mode="MarkdownV2")
            return
    except ValueError:
        await message.answer("❌ Пожалуйста, введите число\.", parse_mode="MarkdownV2")
        return
    
    result = {
        'fasting_days': days,
        'total_days': days,
        'excluded_days': 0,
        'details': 'Ручной ввод количества дней',
        'years': 0
    }
    
    await _show_calculation_result(message, result, state, method="manual")

async def _show_calculation_result(message: Message, result: dict, state: FSMContext, 
                                   end_date=None, start_date=None, method=None):
    """Показ результата расчета с подтверждением"""
    
    # Формируем текст результата
    result_text = "✅ *Расчет завершен\!*\n\n"
    
    if method == "manual" or method == "years":
        result_text += f"📝 *Количество пропущенных дней поста: {result['fasting_days']}*\n\n"
    else:
        if start_date and end_date:
            result_text += f"📅 Период: с {format_date(start_date)} по {format_date(end_date)}\n"
        elif end_date:
            result_text += f"📅 Период: до {format_date(end_date)}\n"
        
        if result.get('years', 0) > 0:
            result_text += f"🗓️ Количество лет: {result['years']}\n"
        
        result_text += f"📊 Базовых дней поста: {result['total_days']}\n"
        
        if result['excluded_days'] > 0:
            result_text += f"❌ Исключено \(хайд/нифас\): {result['excluded_days']}\n"
        
        result_text += f"\n📝 *Итого пропущенных дней поста: {result['fasting_days']}*\n\n"
        
        # Добавляем детали для женщин
        if result.get('details'):
            result_text += result['details'] + "\n\n"
    
    user = await user_service.get_or_create_user(message.from_user.id)
    result_text += escape_markdown(t(
        "fasting.preview", user.language_code, old=user.fasting_missed_days, new=result["fasting_days"],
    )) + "\n\n"
    if user.fasting_completed_days:
        result_text += escape_markdown(t(
            "fasting.replace", user.language_code, count=user.fasting_completed_days,
        )) + "\n\n"
    result_text += "💾 Сохранить этот результат\?"
    
    preview = await message.answer(
        result_text,
        reply_markup=get_fasting_confirmation_keyboard(user.language_code, user.fasting_completed_days, result["fasting_days"]),
        parse_mode="MarkdownV2"
    )
    await state.update_data(
        calculation_result=result["fasting_days"], calculation_action="manual" if method == "manual" else "calculation",
        previous_counts=(user.fasting_missed_days, user.fasting_completed_days), preview_id=preview.message_id,
    )
    await state.set_state(FastingStates.confirmation)


@router.callback_query(FastingStates.confirmation, F.data.in_({"fast_confirm_save", "fast_confirm_clear"}))
async def save_calculation_result(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    user = await user_service.get_or_create_user(callback.from_user.id)
    lang = user.language_code
    if not user.is_registered or data.get("preview_id") != callback.message.message_id:
        await callback.answer(t("calc.expired", lang), show_alert=True)
        return
    try:
        change = await fasting_repo.apply(
            user.telegram_id, data["calculation_action"], data["calculation_result"],
            source="bot", expected=tuple(data["previous_counts"]),
            reset_completed=callback.data == "fast_confirm_clear",
        )
    except FastingConflict:
        await _show_conflict(callback, lang)
    else:
        await _show_change(callback, change, lang)
    await state.clear()


@router.callback_query(F.data.in_({"fast_confirm_cancel", "fast_calc_cancel"}))
async def cancel_calculation(callback: CallbackQuery, state: FSMContext):
    """Отмена расчета постов"""
    await callback.message.edit_text("❌ Расчет отменен.")
    await state.clear()


def _describe_change(change: FastingChange, lang: str) -> str:
    lines = []
    if change.action in {"manual", "calculation", "reset"}:
        lines.append(t(f"fasting.saved.{change.action}", lang))
    if change.missed_before != change.missed_after:
        icon = "📝" if change.missed_after > change.missed_before else "↩️"
        lines.append(f"{icon} {t('fasting.missedDays', lang)}: {change.missed_before} → {change.missed_after}")
    if change.completed_before != change.completed_after:
        icon = "✅" if change.completed_after > change.completed_before else "↩️"
        lines.append(f"{icon} {t('fasting.completedDays', lang)}: {change.completed_before} → {change.completed_after}")
    lines.append(f"⏳ {t('fasting.leftLabel', lang)}: {change.remaining_before} → {change.remaining_after}")
    return "\n".join(lines)


async def _show_change(callback: CallbackQuery, change: FastingChange, lang: str):
    text = _describe_change(change, lang) if change.changed else t("fasting.unchanged", lang)
    if change.action == "completed" and change.remaining_before > 0 and change.remaining_after == 0:
        text += "\n\n" + t("fasting.finished", lang)
    await show_callback_result(callback, text)
    calendar = await fasting_calendar(callback.from_user.id)
    await send_result_message(
        callback.message, _menu_title(calendar, lang),
        reply_markup=get_fasting_keyboard(lang, calendar),
    )


async def _show_conflict(callback: CallbackQuery, lang: str):
    calendar = await fasting_calendar(callback.from_user.id)
    await show_callback_result(
        callback, t("fasting.changed", lang),
        reply_markup=get_fasting_keyboard(lang, calendar),
    )


async def _show_history(callback: CallbackQuery, lang: str):
    if callback.message.chat.type != ChatType.PRIVATE:
        await callback.answer(t("fasting.private", lang), show_alert=True)
        return
    _, _, cursor = callback.data.partition(":")
    before_id = int(cursor) if cursor else None
    if before_id is not None and not 0 < before_id < 2**63:
        await callback.answer(t("calc.expired", lang))
        return
    events = await fasting_repo.history(callback.from_user.id, HISTORY_PAGE_SIZE + 1, before_id)
    lines = [t("fasting.historyTitle", lang)]
    if not events:
        lines.append(t("fasting.empty", lang))
    for event in events[:HISTORY_PAGE_SIZE]:
        when = event.created_at.astimezone(MOSCOW).strftime("%d.%m.%Y %H:%M")
        source = t(f"fasting.{event.source}", lang)
        lines.append(f"{when} · {source}\n{_describe_change(event, lang)}")
    next_cursor = events[HISTORY_PAGE_SIZE - 1].id if len(events) > HISTORY_PAGE_SIZE else None
    await show_callback_result(
        callback, "\n\n".join(lines), reply_markup=get_fasting_history_keyboard(lang, next_cursor),
    )


def _menu_title(calendar, lang):
    return "\n\n".join(filter(None, (t("menu.fasting", lang), today_caption(calendar, lang))))


async def _refresh_buttons(callback, calendar, lang):
    await show_callback_result(
        callback, _menu_title(calendar, lang), popup=t("fastDay.stale", lang),
        reply_markup=get_fasting_keyboard(lang, calendar),
    )


async def _day_action(callback, user, calendar):
    lang = user.language_code
    data = callback.data
    today = calendar["today"]
    if data.startswith("fm:"):
        try:
            month = date.fromisoformat(data[3:] + "-01")
        except ValueError:
            return await callback.answer(t("calc.expired", lang))
        if month.year < 1900 or month >= today:
            return await callback.answer(t("fastDay.unavailable", lang))
        title = t("fastDay.months", lang).split()[month.month - 1] + f" {month.year}"
        return await show_callback_result(
            callback, t("fastDay.pick", lang) + "\n\n" + title, reply_markup=past_month(calendar, lang, month),
        )

    _, action, day, token = data.split(":")
    try:
        value = date.fromisoformat(day)
    except ValueError:
        return await callback.answer(t("calc.expired", lang))
    if token != calendar["revision"][:24]:
        if action == "clear":
            return await callback.answer(t("fastDay.cannot", lang), show_alert=True)
        return await _refresh_buttons(callback, calendar, lang)
    kind = day_type(calendar, day)
    old = calendar["days"].get(day)
    if action == "clear":
        allowed = old and (value == today or old in ("regular", "recorded"))
    elif action in ("pick", "past", "record"):
        allowed = value.year >= 1900 and value < today and kind == "ordinary" and not old
    else:
        actions = {"ramadan": ("observed","askMiss","missed"),
                   "plan": ("kaffarat","askSkip","skip"), "ordinary": ("regular",)}
        allowed = value == today and not old and action in actions.get(kind, ())
    if not allowed:
        return await _refresh_buttons(callback, calendar, lang)

    caption = value.strftime("%d.%m.%Y")
    if action in ("pick", "askSkip", "askMiss"):
        prompt = action
        if action == "pick":
            prompt = "askPast" if calendar["totals"]["fasting_remaining_days"] else "noDebt"
        return await show_callback_result(
            callback, caption + "\n\n" + t("fastDay." + prompt, lang),
            reply_markup=day_confirmation(calendar, lang, day, action),
        )

    kid = calendar["slots"].get(day)
    edit = CalendarEdit(
        action="regular" if action in ("past","record") else action,
        day=value, revision=calendar["revision"], include=action != "record",
        kaffarat_id=kid if action in ("kaffarat", "skip") else None,
    )
    try:
        updated = await fasting_calendar(user.telegram_id, edit, source="bot")
    except FastingConflict:
        latest = await fasting_calendar(user.telegram_id)
        if latest["revision"] == calendar["revision"]:
            return await callback.answer(t("fastDay.cannot", lang), show_alert=True)
        return await _refresh_buttons(callback, latest, lang)

    status = updated["days"].get(day, "clear")
    lines = [caption + " · " + t("fastDay." + status, lang)]
    if kid:
        lines.append(plan_caption(updated, kid, lang))
        if any(k["id"] == kid and k["progress"]["streak"] == 60 for k in updated["kaffarats"]):
            lines.append(t("fastDay.success", lang))
    before, after = calendar["totals"], updated["totals"]
    if before != after:
        change = FastingChange(
            "missed" if before["fasting_missed_days"] != after["fasting_missed_days"] else "completed",
            "bot", before["fasting_missed_days"], after["fasting_missed_days"],
            before["fasting_completed_days"], after["fasting_completed_days"],
        )
        lines.append(_describe_change(change, lang))
        if change.action == "completed" and change.remaining_before and not change.remaining_after:
            lines.append(t("fasting.finished", lang))
    undo = None
    if value < today and action != "clear":
        undo = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
            text=t("fastDay.undo", lang), callback_data=day_callback(updated,"clear",day),
        )]])
    await show_callback_result(callback, "\n".join(lines), reply_markup=undo)
    title = _menu_title(updated, lang) if value < today or action == "clear" else t("menu.fasting", lang)
    await send_result_message(callback.message, title,
                              reply_markup=get_fasting_keyboard(lang, updated))


@router.callback_query(F.data.regexp(r"^fm:[0-9]{4}-[0-9]{2}$"))
@router.callback_query(F.data.regexp(r"^fd:(?:idle|busy|[a-zA-Z]+:[0-9]{4}-[0-9]{2}-[0-9]{2}:[0-9a-f]{24})$"))
async def handle_fasting_dates(callback: CallbackQuery):
    user = await user_service.get_or_create_user(callback.from_user.id)
    if not user.is_registered or callback.message.chat.type != ChatType.PRIVATE:
        return await callback.answer(t("fasting.private", user.language_code), show_alert=True)
    if callback.data == "fd:idle":
        return await callback.answer()
    if callback.data == "fd:busy":
        return await callback.answer(t("fastDay.unavailable", user.language_code), show_alert=True)
    await _day_action(callback, user, await fasting_calendar(user.telegram_id))


@router.callback_query(F.data.in_({"fast_completed", "fast_missed", "fast_stats", "fast_reset", "fast_done"}))
@router.callback_query(F.data.regexp(r"^fast_history(?::[0-9]+)?$"))
@router.callback_query(F.data.regexp(r"^fast_reset:[0-9]+:[0-9]+$"))
@router.callback_query(F.data.regexp(r"^fast_adjust_(?:missed|completed)_[0-9]+$"))
async def handle_fasting_actions(callback: CallbackQuery):
    user = await user_service.get_or_create_user(callback.from_user.id)
    lang = user.language_code
    if not user.is_registered:
        await callback.answer("❌ Сначала пройди регистрацию", show_alert=True)
        return

    action, _, args = callback.data.removeprefix("fast_").partition(":")
    if action == "history":
        await _show_history(callback, lang)
        return
    if callback.message.chat.type != ChatType.PRIVATE:
        return await callback.answer(t("fasting.private", lang), show_alert=True)
    if action in {"stats", "done"}:
        calendar = await fasting_calendar(user.telegram_id)
        keyboard = get_fasting_keyboard(lang, calendar)
        if action == "done":
            await callback.answer()
            await callback.message.edit_text(fasting_menu_text(user, calendar), reply_markup=keyboard, parse_mode="MarkdownV2")
        else:
            await callback.answer()
            await callback.message.answer(fasting_menu_text(user), parse_mode="MarkdownV2")
        return

    amount = 1
    expected = None
    if action == "reset":
        if not args:
            if not (user.fasting_missed_days or user.fasting_completed_days):
                await callback.answer(t("fasting.unchanged", lang))
                return
            await show_callback_result(
                callback, t("fasting.confirmReset", lang, missed=user.fasting_missed_days,
                            completed=user.fasting_completed_days),
                reply_markup=get_fasting_reset_keyboard(lang, user.fasting_missed_days, user.fasting_completed_days),
            )
            return
        missed, completed = args.split(":")
        expected = (int(missed), int(completed))
    elif action.startswith("adjust_"):
        _, action, count = action.split("_")
        amount = int(count)
        if amount <= 0:
            await callback.answer(t("calc.numberError", lang), show_alert=True)
            return
    # Legacy completion buttons lack a date and a revision. Never guess which day to debit.
    if action in ("completed", "missed"):
        calendar = await fasting_calendar(user.telegram_id)
        if action == "completed" and not calendar["totals"]["fasting_remaining_days"]:
            return await callback.answer(t("fasting.nothingLeft", lang), show_alert=True)
        if action == "completed" or day_type(calendar, calendar["today"].isoformat()) != "ordinary":
            return await _refresh_buttons(callback, calendar, lang)
    try:
        change = await fasting_repo.apply(user.telegram_id, action, amount, source="bot", expected=expected)
    except FastingConflict:
        return await _show_conflict(callback, lang)
    await _show_change(callback, change, lang)
