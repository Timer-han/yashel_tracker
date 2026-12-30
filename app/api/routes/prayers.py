from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ...core.config import config
from ...core.database.models.user import User
from ...core.database.repositories.prayer_history_repository import PrayerHistoryRepository
from ...core.database.repositories.prayer_repository import PrayerTotalsChanged
from ...core.services.calculation_service import CalculationService
from ...core.services.prayer_service import PrayerService
from ...core.services.prayer_calculation import CalculationError, calculate_by_dates, from_missed_days
from ..deps import get_current_user
from ..schemas.prayer import (
    FemaleComplexCalcRequest,
    FemaleCalculationResponse,
    MissedDaysRequest,
    MaleSimpleCalcRequest,
    MaleWithBreaksCalcRequest,
    MissedIncreaseRequest,
    PrayerCountsResponse,
    PrayerHistoryItem,
    PrayerItem,
    PrayerResetRequest,
    PrayerSetRequest,
    PrayerUpdateRequest,
)

router = APIRouter(prefix="/prayers", tags=["prayers"])

_calc_service = CalculationService()
_prayer_service = PrayerService()
_history_repo = PrayerHistoryRepository()


def _require_known_prayer_type(prayer_type: str) -> None:
    if prayer_type not in config.PRAYER_TYPES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="unknown_prayer_type")


@router.post("/calculate/male-simple", response_model=PrayerCountsResponse)
async def calculate_male_simple(payload: MaleSimpleCalcRequest):
    counts = _calc_service.calculate_male_prayers_simple(payload.maturity_date, payload.prayer_start_date)
    return PrayerCountsResponse(counts=counts)


@router.post("/calculate/male-with-breaks", response_model=PrayerCountsResponse)
async def calculate_male_with_breaks(payload: MaleWithBreaksCalcRequest):
    counts = _calc_service.calculate_male_prayers_with_breaks(
        payload.maturity_date, payload.prayer_start_date, payload.break_days
    )
    return PrayerCountsResponse(counts=counts)


@router.post("/calculate/missed-days", response_model=PrayerCountsResponse)
async def calculate_missed_days(payload: MissedDaysRequest):
    return PrayerCountsResponse(counts=from_missed_days(payload.days))


@router.post("/calculate/female-complex", response_model=FemaleCalculationResponse)
async def calculate_female_complex(payload: FemaleComplexCalcRequest):
    today = date.today()
    events = [*(payload.births_data or []), *(payload.miscarriages_data or [])]
    if (payload.prayer_start_date > today
            or (payload.menopause_date and payload.menopause_date > today)
            or any(e.date > today or e.conception_date > today
                   or (e.cycle_resume_date and e.cycle_resume_date > today) for e in events)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="future_date")
    try:
        return calculate_by_dates(**payload.model_dump(exclude_none=True))
    except CalculationError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)) from error


@router.post("/set")
async def set_prayers(payload: PrayerSetRequest, user: User = Depends(get_current_user)):
    for prayer_type in payload.prayers:
        _require_known_prayer_type(prayer_type)

    try:
        await _prayer_service.set_user_prayers(
            user.telegram_id, payload.prayers, expected_totals=payload.expected_totals,
            reset_completed_from=payload.reset_completed_from,
        )
    except PrayerTotalsChanged as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="prayer_totals_changed") from error
    return {"ok": True}


@router.get("", response_model=List[PrayerItem])
async def get_prayers(user: User = Depends(get_current_user)):
    prayers = await _prayer_service.get_user_prayers(user.telegram_id)
    return [
        PrayerItem(
            prayer_type=p.prayer_type,
            total_missed=p.total_missed,
            completed=p.completed,
            remaining=p.remaining,
        )
        for p in prayers
    ]


@router.put("")
async def update_specific_prayers(payload: PrayerSetRequest, user: User = Depends(get_current_user)):
    for prayer_type in payload.prayers:
        _require_known_prayer_type(prayer_type)

    try:
        await _prayer_service.update_specific_prayers(
            user.telegram_id, payload.prayers, expected_totals=payload.expected_totals,
            reset_completed_from=payload.reset_completed_from,
        )
    except PrayerTotalsChanged as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="prayer_totals_changed") from error
    return {"ok": True}


@router.delete("")
async def reset_prayers(payload: PrayerResetRequest, user: User = Depends(get_current_user)):
    try:
        await _prayer_service.reset_user_prayers(user.telegram_id, expected_counts=payload.expected_counts)
    except PrayerTotalsChanged as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="prayer_totals_changed") from error
    return {"ok": True}


@router.get("/history", response_model=List[PrayerHistoryItem])
async def get_prayer_history(
    limit: int = Query(50, ge=1, le=100),
    before_id: int | None = Query(None, gt=0, le=2**63 - 1),
    user: User = Depends(get_current_user),
):
    history = await _history_repo.get_user_history(user.telegram_id, limit=limit, before_id=before_id)
    return [
        PrayerHistoryItem(
            id=h.id,
            created_at=h.created_at,
            prayer_type=h.prayer_type,
            action=h.action,
            amount=h.amount,
            previous_value=h.previous_value,
            new_value=h.new_value,
            comment=h.comment,
        )
        for h in history
    ]


@router.patch("/{prayer_type}")
async def update_prayer_count(prayer_type: str, payload: PrayerUpdateRequest, user: User = Depends(get_current_user)):
    _require_known_prayer_type(prayer_type)
    mark_id = await _prayer_service.update_prayer_count(user.telegram_id, prayer_type, payload.change)
    if mark_id is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="mark_unavailable")
    return {"ok": True, "mark_id": mark_id}


@router.post("/{prayer_type}/missed")
async def increase_missed_prayers(prayer_type: str, payload: MissedIncreaseRequest, user: User = Depends(get_current_user)):
    _require_known_prayer_type(prayer_type)
    mark_id = await _prayer_service.increase_missed_prayers(user.telegram_id, prayer_type, payload.amount)
    if mark_id is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="mark_unavailable")
    return {"ok": True, "mark_id": mark_id}


@router.post("/{prayer_type}/undo/{mark_id}")
async def undo_mark(prayer_type: str, mark_id: int, user: User = Depends(get_current_user)):
    _require_known_prayer_type(prayer_type)
    if not await _prayer_service.undo_mark(user.telegram_id, prayer_type, mark_id):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="mark_unavailable")
    return {"ok": True}
