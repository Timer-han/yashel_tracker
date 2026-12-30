from typing import Dict

from pydantic import BaseModel

from ...core.calendar_edit import CalendarEdit as CalendarEdit
from ...core.database.repositories.fasting_repository import FastingEvent


class UserStatisticsResponse(BaseModel):
    total_missed: int
    total_completed: int
    total_remaining: int
    prayers: Dict[str, Dict[str, int]]


class ExportResponse(BaseModel):
    fasting_calendar: Dict
    profile: Dict
    prayers: list
    history: list
    fasting_history: list[FastingEvent]
