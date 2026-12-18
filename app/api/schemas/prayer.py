from datetime import date
from typing import Annotated, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator

from ...core.database.models.prayer import MAX_PRAYER_COUNT

NonNegativeInt = Annotated[int, Field(ge=0)]
PrayerCount = Annotated[int, Field(ge=0, le=MAX_PRAYER_COUNT)]


class PrayerCalcPeriod(BaseModel):
    maturity_date: date
    prayer_start_date: date

    @model_validator(mode="after")
    def validate_date_order(self):
        if self.prayer_start_date < self.maturity_date:
            raise ValueError("prayer_start_date must be on or after maturity_date")
        return self


class MaleSimpleCalcRequest(PrayerCalcPeriod):
    pass


class MaleWithBreaksCalcRequest(PrayerCalcPeriod):
    break_days: NonNegativeInt = 0


class HaydData(BaseModel):
    use_total: bool = False
    average_hayd: Optional[Annotated[float, Field(ge=0, allow_inf_nan=False)]] = None
    total_hayd_days: Optional[NonNegativeInt] = None


class PregnancyEvent(BaseModel):
    date: date
    conception_date: date
    nifas_days: NonNegativeInt


class FemaleComplexCalcRequest(PrayerCalcPeriod):
    regular_cycle: bool = True
    hayd_data: HaydData
    births_data: Optional[List[PregnancyEvent]] = None
    miscarriages_data: Optional[List[PregnancyEvent]] = None
    menopause_date: Optional[date] = None


class PrayerCountsResponse(BaseModel):
    counts: Dict[str, int]


class PrayerItem(BaseModel):
    prayer_type: str
    total_missed: int
    completed: int
    remaining: int


class PrayerSetRequest(BaseModel):
    prayers: Dict[str, PrayerCount]
    expected_totals: Optional[Dict[str, NonNegativeInt]] = None
    reset_completed_from: Optional[Dict[str, NonNegativeInt]] = None

    @model_validator(mode="after")
    def validate_expected_types(self):
        if self.expected_totals is not None and self.expected_totals.keys() != self.prayers.keys():
            raise ValueError("expected_totals must match the provided prayer types")
        if self.reset_completed_from is not None and (
            self.expected_totals is None or self.reset_completed_from.keys() != self.prayers.keys()
        ):
            raise ValueError("reset_completed_from requires both counters for every prayer")
        return self


class PrayerResetRequest(BaseModel):
    expected_counts: Dict[str, tuple[NonNegativeInt, NonNegativeInt]]


class PrayerUpdateRequest(BaseModel):
    change: int


class MissedIncreaseRequest(BaseModel):
    amount: Annotated[int, Field(gt=0, le=MAX_PRAYER_COUNT)] = 1


class PrayerHistoryItem(BaseModel):
    prayer_type: str
    action: str
    amount: int
    previous_value: int
    new_value: int
    comment: Optional[str] = None
