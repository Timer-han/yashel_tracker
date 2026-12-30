from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from ....core.i18n import t

def get_male_calculation_method_keyboard(lang: str = "ru") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("calc.detailed", lang), callback_data="male_know_maturity")
    builder.button(text=t("calc.simple", lang), callback_data="male_manual")
    builder.button(text=t("calc.manual", lang), callback_data="manual_individual")
    builder.adjust(1)
    return builder.as_markup()


def get_female_calculation_method_keyboard(lang: str = "ru") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("calc.manual", lang), callback_data="manual_individual")
    builder.button(text=t("calc.simple", lang), callback_data="female_manual")
    builder.button(text=t("calc.detailed", lang), callback_data="female_know_maturity")
    builder.adjust(1)
    return builder.as_markup()


def calculation_options(lang: str, *options: str, token: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for key in options:
        label = "sourceButton" if key == "source" else key
        builder.button(text=t("calc." + label, lang), callback_data=f"calc:{key}:{token}")
    builder.adjust(1)
    return builder.as_markup()


def get_individual_prayer_input_keyboard(
    entered_prayers: dict[str, int] | None = None, lang: str = "ru",
) -> InlineKeyboardMarkup:
    """Клавиатура для ввода количества по каждому намазу"""
    builder = InlineKeyboardBuilder()
    entered_prayers = entered_prayers or {}

    prayer_order = ['fajr', 'zuhr', 'asr', 'maghrib', 'isha', 'witr', 'zuhr_safar', 'asr_safar', 'isha_safar']
    
    for prayer_type in prayer_order:
        text = t("prayers." + prayer_type, lang)
        if prayer_type in entered_prayers:
            text = f"✓ {text}"

        builder.add(InlineKeyboardButton(
            text=text,
            callback_data=f"input_individual_{prayer_type}"
        ))
    
    # Показываем кнопку завершения только если что-то введено
    if entered_prayers:
        builder.add(InlineKeyboardButton(text=t("calc.finish", lang), callback_data="finish_individual_input"))
    
    builder.adjust(3, 3, 3, 1)
    return builder.as_markup()

def get_yes_no_keyboard(yes_callback: str, no_callback: str) -> InlineKeyboardMarkup:
    """Универсальная клавиатура Да/Нет"""
    builder = InlineKeyboardBuilder()
    
    builder.add(InlineKeyboardButton(text="✅ Да", callback_data=yes_callback))
    builder.add(InlineKeyboardButton(text="❌ Нет", callback_data=no_callback))
    
    builder.adjust(2)
    return builder.as_markup()

def get_calculation_confirmation_keyboard(
    draft_id: str, lang: str, *, has_progress: bool = False, confirm_reset: bool = False,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if confirm_reset:
        builder.button(text=t("prayers.reset_save", lang), callback_data=f"prayer_calc_confirm_reset:{draft_id}")
    else:
        label = "prayers.keep" if has_progress else "prayers.save"
        builder.button(text=t(label, lang), callback_data=f"prayer_calc_save:{draft_id}")
    if has_progress:
        builder.button(text=t("prayers.reset", lang), callback_data=f"prayer_calc_reset:{draft_id}")
    builder.button(text=t("prayers.cancel", lang), callback_data=f"prayer_calc_cancel:{draft_id}")
    builder.adjust(1)
    return builder.as_markup()


def get_continue_or_finish_keyboard(continue_callback: str, finish_callback: str) -> InlineKeyboardMarkup:
    """Клавиатура продолжить/завершить (для циклов)"""
    builder = InlineKeyboardBuilder()
    
    builder.add(InlineKeyboardButton(text="➡️ Продолжить", callback_data=continue_callback))
    builder.add(InlineKeyboardButton(text="✅ Завершить", callback_data=finish_callback))
    
    builder.adjust(2)
    return builder.as_markup()

# Для совместимости с существующим кодом
def get_calculation_method_keyboard() -> InlineKeyboardMarkup:
    """Старая клавиатура - перенаправляем на мужскую"""
    return get_male_calculation_method_keyboard()

# def get_female_calculation_method_keyboard() -> InlineKeyboardMarkup:
#     """Клавиатура выбора метода расчета для женщин"""
#     return get_female_calculation_method_keyboard()
