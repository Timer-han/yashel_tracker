from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import Command
from ...utils.text_messages import text_message
from ....core.i18n import menu_variants

router = Router()

@router.message(Command("help"))
@router.message(F.text.in_(menu_variants("menu.help")))
async def cmd_help(message: Message):
    """Обработчик команды помощи"""
    help_text = text_message.HELP_TEXT
    
    await message.answer(help_text, parse_mode="MarkdownV2")