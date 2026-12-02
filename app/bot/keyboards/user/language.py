from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from ....core.i18n import SUPPORTED_LANGUAGES, t


def get_language_keyboard() -> InlineKeyboardMarkup:
    """Каждая кнопка подписана на своём собственном языке, чтобы быть узнаваемой
    независимо от текущего языка интерфейса пользователя."""
    builder = InlineKeyboardBuilder()

    for lang in SUPPORTED_LANGUAGES:
        builder.add(InlineKeyboardButton(text=t(f"language.button.{lang}", lang), callback_data=f"set_language_{lang}"))

    builder.adjust(1)

    return builder.as_markup()
