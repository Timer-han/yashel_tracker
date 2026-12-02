import secrets
from datetime import datetime, timedelta
from typing import Optional

from ..config import config
from ..database.models.web_login_code import WebLoginCode
from ..database.repositories.web_login_code_repository import WebLoginCodeRepository


class WebLoginService:
    """Одноразовые коды для входа на сайт через бота (запасной способ авторизации)"""

    def __init__(self):
        self.repo = WebLoginCodeRepository()

    async def generate_code(self, telegram_id: int) -> str:
        """Генерация 6-значного одноразового кода для данного пользователя"""
        expires_at = datetime.now() + timedelta(minutes=config.WEB_LOGIN_CODE_TTL_MINUTES)
        for _ in range(10):
            code = f"{secrets.randbelow(1_000_000):06d}"
            created = await self.repo.create_code(
                WebLoginCode(telegram_id=telegram_id, code=code, expires_at=expires_at)
            )
            if created is not None:
                return code
        raise RuntimeError("Не удалось создать уникальный код входа")

    async def verify_code(self, code: str) -> Optional[int]:
        """Проверка кода: если действителен -- помечает использованным и возвращает telegram_id"""
        return await self.repo.consume_code(code)
