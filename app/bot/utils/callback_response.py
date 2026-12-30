import asyncio
import logging

from aiogram.exceptions import (
    TelegramAPIError, TelegramBadRequest, TelegramNetworkError, TelegramNotFound,
    TelegramRetryAfter, TelegramServerError,
)
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

logger = logging.getLogger(__name__)


async def show_callback_result(
    callback: CallbackQuery, text: str, *, popup: str | None = None,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> bool:
    """Показывает результат. Повторяем только правку сообщения, а не изменение счётчиков."""
    try:
        async with asyncio.timeout(2):
            await callback.answer(popup)
    except (TelegramAPIError, TimeoutError) as error:
        # У ответа на нажатие короткий срок жизни. Само сообщение ещё можно изменить.
        logger.warning("Не удалось ответить на нажатие: %s", type(error).__name__)

    delays = (1, 2)
    for attempt in range(len(delays) + 1):
        try:
            async with asyncio.timeout(5):
                await callback.message.edit_text(text, reply_markup=reply_markup)
            return True
        except TelegramBadRequest as error:
            # Telegram мог применить предыдущую правку до обрыва связи.
            if "message is not modified" in error.message.lower():
                return True
            break
        except TelegramNotFound:
            break
        except TelegramRetryAfter as error:
            if attempt == len(delays) or error.retry_after > 5:
                logger.warning("Telegram отложил отправку результата на %s с", error.retry_after)
                return False
            await asyncio.sleep(error.retry_after)
        except (TelegramNetworkError, TelegramServerError, TimeoutError):
            if attempt == len(delays):
                break
            await asyncio.sleep(delays[attempt])
        except TelegramAPIError as error:
            logger.warning("Не удалось обновить результат: %s", type(error).__name__)
            return False

    # Если исходное сообщение удалено или его нельзя изменить, отправляем ответ отдельно.
    return await send_result_message(callback.message, text, reply_markup=reply_markup)


async def send_result_message(
    message: Message, text: str, *, reply_markup: InlineKeyboardMarkup | None = None,
) -> bool:
    """При потере ответа на отправку Telegram уже мог доставить сообщение."""
    try:
        async with asyncio.timeout(5):
            await message.answer(text, reply_markup=reply_markup)
        return True
    except (TelegramAPIError, TimeoutError) as error:
        logger.warning("Не удалось отправить результат: %s", type(error).__name__)
        return False
