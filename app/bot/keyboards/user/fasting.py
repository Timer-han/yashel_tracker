from calendar import Calendar
from datetime import date, timedelta

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from ....core.i18n import t
from ....core.ramadan import is_ramadan


def _button(text, data):
    return InlineKeyboardButton(text=text, callback_data=data)


def day_callback(calendar, action, day):
    # Telegram limits callbacks to 64 bytes. Recheck the full revision at write time.
    return f"fd:{action}:{day}:{calendar['revision'][:24]}"


def day_type(calendar, day):
    if is_ramadan(day):
        return "ramadan"
    if day in calendar["slots"]:
        return "plan"
    if day in calendar["owners"] or any(
        attempt["problem"] and attempt["start"] <= day <= attempt["until"]
        for plan in calendar["kaffarats"] if not plan["archived"]
        for attempt in plan["attempts"]
    ):
        return "blocked"
    return "ordinary"


def plan_caption(calendar, kid, lang):
    plan = next(k for k in calendar["kaffarats"] if k["id"] == kid)
    return t("fastDay.plan", lang, number=plan["number"], count=plan["progress"]["streak"])


def today_caption(calendar, lang):
    day = calendar["today"].isoformat()
    kind = day_type(calendar, day)
    lines = []
    if kind == "plan":
        lines.append(plan_caption(calendar, calendar["slots"][day], lang))
    elif kind != "ordinary":
        lines.append(t("fastDay." + kind, lang))
    if day in calendar["days"]:
        lines.append(t("fastDay.today", lang) + " · " + t("fastDay." + calendar["days"][day], lang))
    return "\n".join(lines)


def get_fasting_keyboard(lang, calendar):
    today = calendar["today"]
    day = today.isoformat()
    kind = day_type(calendar, day)
    marked = day in calendar["days"]
    rows = []
    if not marked and kind in ("plan", "ramadan"):
        kept, miss = ("kaffarat", "askSkip") if kind == "plan" else ("observed", "askMiss")
        rows.append([_button(t("fastDay.kept", lang), day_callback(calendar, kept, day)),
                     _button(t("fastDay.skipped", lang), day_callback(calendar, miss, day))])
    if kind == "ordinary":
        row = [_button(t("fasting.miss", lang), "fast_missed")]
        if not marked and calendar["totals"]["fasting_remaining_days"]:
            row.append(_button(t("fastDay.complete", lang), day_callback(calendar, "regular", day)))
        rows.append(row)
    if marked and kind != "blocked":
        rows.append([_button(t("fastDay.undo", lang), day_callback(calendar, "clear", day))])
    yesterday = today - timedelta(days=1)
    rows.append([_button(t("fastDay.past", lang), f"fm:{yesterday:%Y-%m}")])
    for pair in (("history", "stats"), ("calculate", "reset")):
        rows.append([_button(t("fasting." + action, lang), "fast_" + action) for action in pair])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def past_month(calendar, lang, month):
    today = calendar["today"]
    last = today - timedelta(days=1)
    index = month.year * 12 + month.month - 1
    rows = []
    nav = []
    for delta, label in [(-12, f"« {month.year-1}"), (-1, "‹"), (1, "›"), (12, f"{month.year+1} »")]:
        year, m = divmod(index + delta, 12)
        if year >= 1900 and date(year, m + 1, 1) <= last:
            nav.append(_button(label, f"fm:{year}-{m+1:02}"))
    if nav:
        rows.append(nav)
    rows.append([_button(text, "fd:idle") for text in t("fastDay.week", lang).split()])
    for week in Calendar().monthdayscalendar(month.year, month.month):
        row = []
        for n in week:
            if not n:
                row.append(_button("·", "fd:idle"))
                continue
            d = month.replace(day=n)
            day = d.isoformat()
            if d >= today or day in calendar["days"] or day_type(calendar, day) != "ordinary":
                row.append(_button(f"·{n}", "fd:busy"))
            else:
                row.append(_button(str(n), day_callback(calendar, "pick", day)))
        rows.append(row)
    rows.append([_button(t("fasting.back", lang), "fast_done")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def day_confirmation(calendar, lang, day, action):
    rows = []
    if action == "pick":
        left = calendar["totals"]["fasting_remaining_days"]
        if left:
            rows.append([_button(t("fastDay.apply", lang, old=left, new=left-1),
                                 day_callback(calendar, "past", day))])
        rows.append([_button(t("fastDay.already", lang), day_callback(calendar, "record", day))])
        back = "fm:" + day[:7]
    else:
        save = "skip" if action == "askSkip" else "missed"
        rows.append([_button(t("fastDay.yes", lang), day_callback(calendar, save, day))])
        back = "fast_done"
    rows.append([_button(t("fasting.cancel", lang), back)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_fasting_history_keyboard(lang: str, before_id: int | None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if before_id is not None:
        builder.button(text=t("fasting.older", lang), callback_data=f"fast_history:{before_id}")
    builder.button(text=t("fasting.back", lang), callback_data="fast_done")
    builder.adjust(1)
    return builder.as_markup()


def get_fasting_reset_keyboard(lang: str, missed: int, completed: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("fasting.keep", lang), callback_data="fast_done")
    builder.button(text=t("fasting.reset", lang), callback_data=f"fast_reset:{missed}:{completed}")
    return builder.as_markup()


def get_fasting_calculation_method_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора метода расчета постов"""
    builder = InlineKeyboardBuilder()
    
    # builder.add(InlineKeyboardButton(
    #     text="🕌 От совершеннолетия до начала постов", 
    #     callback_data="fast_calc_from_age"
    # ))
    builder.add(InlineKeyboardButton(
        text="📅 Задать количество лет", 
        callback_data="fast_calc_years"
    ))
    builder.add(InlineKeyboardButton(
        text="✋ Ввести количество вручную", 
        callback_data="fast_calc_manual"
    ))
    builder.add(InlineKeyboardButton(text="❌ Отмена", callback_data="fast_calc_cancel"))
    
    builder.adjust(2, 1)
    
    return builder.as_markup()

def get_female_fasting_calculation_method_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора метода расчета постов"""
    builder = InlineKeyboardBuilder()
    
    # builder.add(InlineKeyboardButton(
    #     text="🕌 От совершеннолетия до начала постов", 
    #     callback_data="fast_calc_from_age"
    # ))
    # builder.add(InlineKeyboardButton(
    #     text="📅 Между двумя датами", 
    #     callback_data="fast_calc_years"
    # ))
    builder.add(InlineKeyboardButton(
        text="✋ Ввести количество вручную", 
        callback_data="fast_calc_manual"
    ))
    builder.add(InlineKeyboardButton(text="❌ Отмена", callback_data="fast_calc_cancel"))
    
    builder.adjust(1, 1)
    
    return builder.as_markup()

def get_fasting_confirmation_keyboard(lang: str, completed: int, missed: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if completed <= missed:
        key = "fasting.keepProgress" if completed else "fasting.save"
        builder.button(text=t(key, lang), callback_data="fast_confirm_save")
    if completed:
        builder.button(text=t("fasting.clearProgress", lang), callback_data="fast_confirm_clear")
    builder.button(text=t("fasting.cancel", lang), callback_data="fast_confirm_cancel")
    builder.adjust(1)
    return builder.as_markup()
