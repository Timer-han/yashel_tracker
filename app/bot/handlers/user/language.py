from aiogram import Router
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command

from ....core.i18n import SUPPORTED_LANGUAGES, t
from ....core.services.user_service import UserService
from ...keyboards.user.language import get_language_keyboard

router = Router()
user_service = UserService()


@router.message(Command("language"))
async def cmd_language(message: Message):
    """Смена языка интерфейса бота"""
    user = await user_service.get_or_create_user(telegram_id=message.from_user.id)

    await message.answer(
        t("language.prompt", user.language_code),
        reply_markup=get_language_keyboard()
    )


@router.callback_query(lambda c: c.data and c.data.startswith("set_language_"))
async def process_language_change(callback: CallbackQuery):
    """Обработка выбора языка"""
    lang = callback.data.split("_", 2)[2]
    if lang not in SUPPORTED_LANGUAGES:
        await callback.answer()
        return

    await user_service.set_language(telegram_id=callback.from_user.id, language_code=lang)

    await callback.message.edit_text(t("language.confirmed", lang))
    await callback.answer()
