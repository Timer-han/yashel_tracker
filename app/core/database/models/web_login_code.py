from datetime import datetime
from .base import BaseModel


class WebLoginCode(BaseModel):
    """Одноразовый код для входа на сайт через бота (запасной способ авторизации)"""

    def __init__(
        self,
        telegram_id: int,
        code: str,
        expires_at: datetime,
        used_at: datetime = None,
    ):
        super().__init__()
        self.telegram_id = telegram_id
        self.code = code
        self.expires_at = expires_at
        self.used_at = used_at
