from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class CalendarEdit(BaseModel, extra="forbid"):
    kaffarat_id: int | None = Field(default=None, ge=1, le=2**53-1, strict=True)
    quantity: int = Field(default=1, ge=1, le=100, strict=True)
    title: str | None = Field(default=None, max_length=64)
    action: Literal["create", "restart", "archive", "restore", "regular", "start", "cancel", "kaffarat", "skip", "observed", "missed", "clear"]
    include: bool | None = Field(default=None, strict=True)
    dates: list[date] = Field(default_factory=list, max_length=60)
    day: date | None = None
    revision: str
