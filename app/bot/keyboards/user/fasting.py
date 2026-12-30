from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from ....core.i18n import t


def get_fasting_keyboard(lang: str = "ru", *, can_complete: bool = True) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=t("fasting.miss", lang), callback_data="fast_missed")
    if can_complete:
        builder.button(text=t("fasting.complete", lang), callback_data="fast_completed")
    for action in ("history", "stats", "calculate", "reset"):
        builder.button(text=t(f"fasting.{action}", lang), callback_data=f"fast_{action}")
    builder.adjust(2 if can_complete else 1, 2, 2)
    return builder.as_markup()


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


def get_fasting_action_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура быстрых действий с постами"""
    builder = InlineKeyboardBuilder()
    
    # Быстрые действия для восполнения
    builder.add(
        InlineKeyboardButton(text="✅ +1", callback_data="fast_adjust_completed_1"),
        InlineKeyboardButton(text="✅ +3", callback_data="fast_adjust_completed_3"),
        InlineKeyboardButton(text="✅ +7", callback_data="fast_adjust_completed_7")
    )
    
    # Быстрые действия для пропущенных
    builder.add(
        InlineKeyboardButton(text="−1", callback_data="fast_adjust_missed_1"),
        InlineKeyboardButton(text="−3", callback_data="fast_adjust_missed_3"),
        InlineKeyboardButton(text="−7", callback_data="fast_adjust_missed_7")
    )
    
    builder.add(InlineKeyboardButton(text="✅ Готово", callback_data="fast_done"))
    
    builder.adjust(3, 3, 1)
    
    return builder.as_markup()