from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class BroadcastRequest(BaseModel):
    message_text: str
    gender: Optional[str] = None
    city: Optional[str] = None
    min_age: Optional[int] = None
    max_age: Optional[int] = None
    photo: Optional[str] = None
    video: Optional[str] = None
    exclude_disabled_notifications: bool = False


class BroadcastResult(BaseModel):
    sent: int
    errors: int
    total_users: int


class GlobalStatisticsResponse(BaseModel):
    total_users: int
    prayer_statistics: List[Dict[str, Any]]
    user_statistics: Dict[str, Any]


class PeriodStatisticsResponse(BaseModel):
    start_date: date
    end_date: date
    new_accounts: int
    prayer_users: int
    prayer_events: int
    completion_events: int


class UserListItem(BaseModel):
    telegram_id: int
    username: Optional[str] = None
    gender: Optional[str] = None
    city: Optional[str] = None
