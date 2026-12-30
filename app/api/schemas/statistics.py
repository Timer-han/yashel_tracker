from typing import Dict

from pydantic import BaseModel

from ...core.database.repositories.fasting_repository import FastingEvent


class UserStatisticsResponse(BaseModel):
    total_missed: int
    total_completed: int
    total_remaining: int
    prayers: Dict[str, Dict[str, int]]


class ExportResponse(BaseModel):
    profile: Dict
    prayers: list
    history: list
    fasting_history: list[FastingEvent]
