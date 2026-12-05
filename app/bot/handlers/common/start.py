from aiogram import Router
from aiogram.enums import ChatType
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from ...keyboards.user.main_menu import get_main_menu_keyboard, get_moderator_menu_keyboard, get_admin_menu_keyboard
from ...keyboards.user.registration import get_gender_selection_keyboard
from ....core.services.user_service import UserService
from ....core.database.models.user import User
from ....core.config import config
from ....core.i18n import t
from ...states.registration import RegistrationStates

router = Router()
user_service = UserService()


def _localized_display_name(user: User) -> str:
    """Локализованная версия User.display_name (для уже отретушированных хендлеров)"""
    if user.username:
        return user.username
    if user.gender == "male":
        return t("common.brother", user.language_code)
    if user.gender == "female":
        return t("common.sister", user.language_code)
    return t("common.user_generic", user.language_code)


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """Обработчик команды /start"""
    await state.clear()

    user = await user_service.get_or_create_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        telegram_language_code=message.from_user.language_code
    )

    if not user.is_registered:
        await message.answer(
            t("start.welcome_new", user.language_code),
            reply_markup=get_gender_selection_keyboard()
        )
        await state.set_state(RegistrationStates.gender_selection)
    else:
        # Показываем соответствующее меню в зависимости от роли
        if user.role == config.Roles.ADMIN:
            keyboard = get_admin_menu_keyboard(user.language_code)
            menu_title = t("start.menu_title.admin", user.language_code)
        elif user.role == config.Roles.MODERATOR:
            keyboard = get_moderator_menu_keyboard(user.language_code)
            menu_title = t("start.menu_title.moderator", user.language_code)
        else:
            keyboard = get_main_menu_keyboard(user.language_code)
            menu_title = t("start.menu_title.user", user.language_code)

        await message.answer(
            t("start.welcome_back", user.language_code,
              display_name=_localized_display_name(user), menu_title=menu_title),
            reply_markup=keyboard
        )

    if message.chat.type == ChatType.PRIVATE and config.WEB_APP_URL.startswith("https://"):
        website_button = InlineKeyboardButton(
            text=t("start.open_website", user.language_code), web_app=WebAppInfo(url=config.WEB_APP_URL),
        )
        await message.answer(
            t("start.website_hint", user.language_code),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[website_button]]),
        )
