from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from typing import List
from ....core.config import config
from ....core.i18n import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES, t

def get_main_menu_keyboard(lang: str = DEFAULT_LANGUAGE) -> ReplyKeyboardMarkup:
    """Основное меню пользователя"""
    builder = ReplyKeyboardBuilder()

    builder.add(KeyboardButton(text=t("menu.mark_prayers", lang)))
    builder.add(KeyboardButton(text=t("menu.fasting", lang)))
    builder.add(KeyboardButton(text=t("menu.calculate_prayers", lang)))
    builder.add(KeyboardButton(text=t("menu.help", lang)))
    builder.add(KeyboardButton(text=t("menu.my_statistics", lang)))
    builder.add(KeyboardButton(text=t("menu.settings", lang)))

    builder.adjust(2, 2, 2)

    return builder.as_markup(resize_keyboard=True)


def get_moderator_menu_keyboard(lang: str = DEFAULT_LANGUAGE) -> ReplyKeyboardMarkup:
    """Меню модератора"""
    builder = ReplyKeyboardBuilder()

    # Обычные функции пользователя
    builder.add(KeyboardButton(text=t("menu.mark_prayers", lang)))
    builder.add(KeyboardButton(text=t("menu.fasting", lang)))
    builder.add(KeyboardButton(text=t("menu.calculate_prayers", lang)))
    builder.add(KeyboardButton(text=t("menu.help", lang)))

    # Функции модератора
    builder.add(KeyboardButton(text=t("menu.broadcast", lang)))
    builder.add(KeyboardButton(text=t("menu.general_statistics", lang)))

    builder.add(KeyboardButton(text=t("menu.my_statistics", lang)))
    builder.add(KeyboardButton(text=t("menu.settings", lang)))

    builder.adjust(2, 2, 2, 2)

    return builder.as_markup(resize_keyboard=True)

def get_admin_menu_keyboard(lang: str = DEFAULT_LANGUAGE) -> ReplyKeyboardMarkup:
    """Меню администратора"""
    builder = ReplyKeyboardBuilder()

    # Обычные функции пользователя
    builder.add(KeyboardButton(text=t("menu.mark_prayers", lang)))
    builder.add(KeyboardButton(text=t("menu.fasting", lang)))
    builder.add(KeyboardButton(text=t("menu.calculate_prayers", lang)))
    builder.add(KeyboardButton(text=t("menu.help", lang)))

    # Функции модератора
    builder.add(KeyboardButton(text=t("menu.general_statistics", lang)))
    builder.add(KeyboardButton(text=t("menu.broadcast", lang)))

    # Функции администратора

    builder.add(KeyboardButton(text=t("menu.admin_management", lang)))
    builder.add(KeyboardButton(text=t("menu.my_statistics", lang)))
    builder.add(KeyboardButton(text=t("menu.settings", lang)))

    builder.adjust(2, 2, 2, 3)

    return builder.as_markup(resize_keyboard=True)


MAIN_MENU_TEXTS = frozenset(
    button.text
    for build in (get_main_menu_keyboard, get_moderator_menu_keyboard, get_admin_menu_keyboard)
    for lang in SUPPORTED_LANGUAGES
    for row in build(lang).keyboard
    for button in row
)
