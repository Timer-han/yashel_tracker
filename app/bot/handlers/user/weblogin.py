from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command

from ....core.config import config
from ....core.services.weblogin_service import WebLoginService

router = Router()
weblogin_service = WebLoginService()


@router.message(Command("weblogin"))
async def cmd_weblogin(message: Message):
    """Запасной способ входа на сайт: одноразовый код, если виджет Telegram недоступен"""
    code = await weblogin_service.generate_code(telegram_id=message.from_user.id)

    await message.answer(
        f"🔑 Код для входа на сайт: {code}\n\n"
        f"Действителен {config.WEB_LOGIN_CODE_TTL_MINUTES} минут и может быть использован только один раз.\n"
        f"Введи его на странице входа на сайте."
    )
