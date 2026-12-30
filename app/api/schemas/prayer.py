from datetime import date, datetime
from typing import Annotated, Dict, List, Optional

from pydantic import BaseModel, Field, model_validator

from ...core.database.models.prayer import MAX_PRAYER_COUNT
from ...core.services.prayer_calculation import without_cycle_details

NonNegativeInt = Annotated[int, Field(ge=0)]
PrayerCount = Annotated[int, Field(strict=True, ge=0, le=MAX_PRAYER_COUNT)]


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


class CycleSample(BaseModel, extra="forbid", strict=True):
    cycles: Annotated[int, Field(gt=0)]
    hayd_days: NonNegativeInt
    days: NonNegativeInt


CycleNumber = Annotated[float, Field(gt=0, allow_inf_nan=False, strict=True)]


class HaydData(BaseModel, extra="forbid", strict=True):
    use_total: bool = False
    average_hayd: CycleNumber | None = None
    cycle_length: CycleNumber | None = None
    cycles_per_year: CycleNumber | None = None
    sample: CycleSample | None = None
    total_hayd_days: NonNegativeInt | None = None


class PregnancyEvent(BaseModel, extra="forbid"):
    date: date
    conception_date: date
    nifas_days: Annotated[int, Field(ge=0, strict=True)]
    hayd_after: CycleNumber | None = None
    cycle_length_after: CycleNumber | None = None
    cycle_resume_date: date | None = None


class FemaleComplexCalcRequest(PrayerCalcPeriod, extra="forbid"):
    regular_cycle: bool = True
    hayd_data: HaydData
    births_data: Optional[List[PregnancyEvent]] = None
    miscarriages_data: Optional[List[PregnancyEvent]] = None
    menopause_date: Optional[date] = None
    on_time: Dict[str, Annotated[int, Field(ge=0, strict=True)]] | None = None

    @model_validator(mode="before")
    @classmethod
    def omit_hidden_cycle_fields(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get("hayd_data"), dict):
            return data
        if data["hayd_data"].get("use_total") is not True:
            return data
        # Скрытые поля старого черновика не участвуют даже в проверке дат.
        data = data.copy()
        for key in ("births_data", "miscarriages_data"):
            if isinstance(data.get(key), list):
                data[key] = [without_cycle_details(e) if isinstance(e, dict) else e for e in data[key]]
        return data


class MissedDaysRequest(BaseModel, extra="forbid", strict=True):
    days: PrayerCount


class PrayerCountsResponse(BaseModel):
    counts: Dict[str, int]


class FemaleCalculationResponse(PrayerCountsResponse):
    period_days: int
    nifas_days: int
    eligible_days: int
    hayd_days: int
    estimated: bool
    used_default_cycle: bool
    on_time: Dict[str, int]
    reserve: Dict[str, int]


class PrayerItem(BaseModel):
    prayer_type: str
    total_missed: int
    completed: int
    remaining: int


class PrayerSetRequest(BaseModel):
    prayers: Dict[str, PrayerCount] = Field(min_length=1)
    expected_totals: Dict[str, PrayerCount]
    reset_completed_from: Optional[Dict[str, PrayerCount]] = None

    @model_validator(mode="after")
    def validate_expected_types(self):
        if self.expected_totals.keys() != self.prayers.keys():
            raise ValueError("expected_totals must match the provided prayer types")
        if self.reset_completed_from is not None and self.reset_completed_from.keys() != self.prayers.keys():
            raise ValueError("reset_completed_from requires both counters for every prayer")
        return self


class PrayerResetRequest(BaseModel):
    expected_counts: Dict[str, tuple[NonNegativeInt, NonNegativeInt]]


class PrayerUpdateRequest(BaseModel):
    change: int


class MissedIncreaseRequest(BaseModel):
    amount: Annotated[int, Field(gt=0, le=MAX_PRAYER_COUNT)] = 1


class PrayerHistoryItem(BaseModel):
    id: int
    created_at: datetime
    prayer_type: str
    action: str
    amount: int
    previous_value: int
    new_value: int
    comment: Optional[str] = None
