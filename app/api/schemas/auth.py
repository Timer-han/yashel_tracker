from typing import Optional

from pydantic import BaseModel, Field


class TelegramWidgetAuth(BaseModel):
    """Payload, возвращаемый Telegram Login Widget"""
    id: int
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    username: Optional[str] = None
    photo_url: Optional[str] = None
    auth_date: int
    hash: str


class WebLoginCodeVerify(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


class AuthUserResponse(BaseModel):
    telegram_id: int
    username: Optional[str] = None
    is_registered: bool
    role: str
    language_code: str
