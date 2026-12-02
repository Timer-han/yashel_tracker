from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ProfileResponse(BaseModel):
    telegram_id: int
    username: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    city: Optional[str] = None
    role: str
    is_registered: bool
    prayer_start_date: Optional[date] = None
    adult_date: Optional[date] = None
    fasting_missed_days: int
    fasting_completed_days: int
    fasting_remaining_days: int
    hayd_average_days: Optional[float] = None
    childbirth_count: int
    notifications_enabled: bool
    language_code: str

    @classmethod
    def from_user(cls, user) -> "ProfileResponse":
        return cls(
            telegram_id=user.telegram_id,
            username=user.username,
            gender=user.gender,
            birth_date=user.birth_date,
            city=user.city,
            role=user.role,
            is_registered=user.is_registered,
            prayer_start_date=user.prayer_start_date,
            adult_date=user.adult_date,
            fasting_missed_days=user.fasting_missed_days,
            fasting_completed_days=user.fasting_completed_days,
            fasting_remaining_days=user.fasting_remaining_days,
            hayd_average_days=user.hayd_average_days,
            childbirth_count=user.childbirth_count,
            notifications_enabled=user.notifications_enabled,
            language_code=user.language_code,
        )


class ProfileUpdate(BaseModel):
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    city: Optional[str] = None


class CompleteRegistration(BaseModel):
    """Поля, реально собираемые при регистрации (как в боте): пол, дата рождения, город.

    adult_date считается на клиенте/сервере по лунному календарю (как в
    registration.py бота) и передаётся готовым. prayer_start_date НЕ собирается при
    регистрации -- он запрашивается отдельно на шаге расчёта намазов (как в боте),
    поэтому он необязателен и обычно остаётся пустым на этом шаге.
    """
    gender: str
    birth_date: date
    city: Optional[str] = None
    adult_date: date
    prayer_start_date: Optional[date] = None
    hayd_average_days: Optional[float] = None
    childbirth_count: int = 0
    childbirth_data: Optional[List[Dict[str, Any]]] = None


class NotificationsUpdate(BaseModel):
    enabled: bool


class LanguageUpdate(BaseModel):
    language_code: str
