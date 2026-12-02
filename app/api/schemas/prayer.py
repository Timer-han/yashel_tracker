from datetime import date
from typing import Dict, List, Optional

from pydantic import BaseModel


class MaleSimpleCalcRequest(BaseModel):
    maturity_date: date
    prayer_start_date: date


class MaleWithBreaksCalcRequest(BaseModel):
    maturity_date: date
    prayer_start_date: date
    break_days: int = 0


class HaydData(BaseModel):
    use_total: bool = False
    average_hayd: Optional[float] = None
    total_hayd_days: Optional[int] = None


class FemaleComplexCalcRequest(BaseModel):
    maturity_date: date
    prayer_start_date: date
    regular_cycle: bool = True
    hayd_data: HaydData
    births_data: Optional[List[Dict]] = None
    miscarriages_data: Optional[List[Dict]] = None
    menopause_date: Optional[date] = None


class PrayerCountsResponse(BaseModel):
    counts: Dict[str, int]


class PrayerItem(BaseModel):
    prayer_type: str
    total_missed: int
    completed: int
    remaining: int


class PrayerSetRequest(BaseModel):
    prayers: Dict[str, int]


class PrayerUpdateRequest(BaseModel):
    change: int


class MissedIncreaseRequest(BaseModel):
    amount: int = 1


class PrayerHistoryItem(BaseModel):
    prayer_type: str
    action: str
    amount: int
    previous_value: int
    new_value: int
    comment: Optional[str] = None
