from aiogram import Dispatcher
from aiogram.types import Message

from ..keyboards.user.main_menu import MAIN_MENU_TEXTS
from ..states.prayer_calculation import PrayerCalculationStates
from .common import start, help, cancel
from .user import registration, statistics, prayer_calculation, prayer_tracking, fasting, weblogin, language
from .moderator import broadcast, user_statistics
from .admin import admin_management
from .user.settings import router as settings_router


async def leave_calculation_on_menu(handler, message: Message, data: dict):
    """Кнопка меню завершает ввод до выбора обработчика даты или числа."""
    if data.get("raw_state") in PrayerCalculationStates and message.text in MAIN_MENU_TEXTS:
        await data["state"].clear()
        data["raw_state"] = None
    return await handler(message, data)


def register_all_handlers(dp: Dispatcher):
    """Регистрация всех обработчиков"""
    dp.message.outer_middleware(leave_calculation_on_menu)
    
    # Общие обработчики
    dp.include_router(start.router)
    dp.include_router(help.router)
    dp.include_router(cancel.router)
    
    # Обработчики пользователей
    dp.include_router(registration.router)
    dp.include_router(statistics.router)
    dp.include_router(prayer_calculation.router)
    dp.include_router(prayer_tracking.router)
    dp.include_router(fasting.router)
    dp.include_router(weblogin.router)
    dp.include_router(language.router)

    # Обработчики модераторов
    dp.include_router(broadcast.router)
    dp.include_router(user_statistics.router)
    
    # Обработчики администраторов
    dp.include_router(admin_management.router)

    dp.include_router(settings_router)
