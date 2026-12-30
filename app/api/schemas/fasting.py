from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class FastingCalcBetweenDatesRequest(BaseModel):
    start_date: date
    end_date: date
    gender: str = "male"
    hayd_average_days: Optional[float] = None
    childbirth_data: Optional[List[Dict[str, Any]]] = None


class FastingCalcByYearsRequest(BaseModel):
    years: int


class FastingCalcResponse(BaseModel):
    total_days: int
    excluded_days: int
    fasting_days: int
    details: str
    years: Optional[float] = None


class FastingResponse(BaseModel):
    fasting_missed_days: int
    fasting_completed_days: int
    fasting_remaining_days: int


class FastingUpdateRequest(BaseModel):
    change: int


class FastingSetRequest(BaseModel, strict=True, extra="forbid"):
    missed: int = Field(ge=0, le=2**53 - 1)
    expected_missed: int = Field(ge=0)
    expected_completed: int = Field(ge=0)
    reset_completed: bool = False
