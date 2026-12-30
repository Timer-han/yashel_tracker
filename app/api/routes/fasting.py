from fastapi import APIRouter, Depends, HTTPException, Query

from ...core.database.models.user import User
from ...core.database.repositories.fasting_repository import (
    FastingAction, FastingConflict, FastingEvent, FastingRepository,
)
from ...core.services.fasting_calculation_service import FastingCalculationService
from ..deps import get_current_user
from ..schemas.fasting import (
    FastingCalcBetweenDatesRequest,
    FastingCalcByYearsRequest,
    FastingCalcResponse,
    FastingResponse,
    FastingUpdateRequest,
    FastingSetRequest,
)

router = APIRouter(prefix="/fasting", tags=["fasting"])

_fasting_calc_service = FastingCalculationService()
_fasting_repo = FastingRepository()


def _user_to_response(user: User) -> FastingResponse:
    return FastingResponse(
        fasting_missed_days=user.fasting_missed_days,
        fasting_completed_days=user.fasting_completed_days,
        fasting_remaining_days=user.fasting_remaining_days,
    )


@router.post("/calculate/between-dates", response_model=FastingCalcResponse)
async def calculate_between_dates(payload: FastingCalcBetweenDatesRequest):
    result = _fasting_calc_service.calculate_fasts_between_dates(
        payload.start_date,
        payload.end_date,
        gender=payload.gender,
        hayd_average_days=payload.hayd_average_days,
        childbirth_data=payload.childbirth_data,
    )
    return FastingCalcResponse(**result)


@router.post("/calculate/by-years", response_model=FastingCalcResponse)
async def calculate_by_years(payload: FastingCalcByYearsRequest):
    result = _fasting_calc_service.calculate_fasts_by_years(payload.years)
    return FastingCalcResponse(**result)


@router.get("", response_model=FastingResponse)
async def get_fasting(user: User = Depends(get_current_user)):
    return _user_to_response(user)


@router.get("/history", response_model=list[FastingEvent])
async def get_fasting_history(
    limit: int = Query(50, ge=1, le=100),
    before_id: int | None = Query(None, ge=1, le=2**63 - 1),
    user: User = Depends(get_current_user),
):
    return await _fasting_repo.history(user.telegram_id, limit, before_id)


@router.put("", response_model=FastingResponse)
async def save_calculation(payload: FastingSetRequest, user: User = Depends(get_current_user)):
    return await _adjust(
        user, "calculation", payload.missed, reset_completed=payload.reset_completed,
        expected=(payload.expected_missed, payload.expected_completed),
    )


async def _adjust(
    user: User, counter: FastingAction, change: int, *,
    reset_completed: bool = False, expected: tuple[int, int] | None = None,
) -> FastingResponse:
    try:
        result = await _fasting_repo.apply(
            user.telegram_id, counter, change, source="web", reset_completed=reset_completed, expected=expected,
        )
    except FastingConflict as error:
        raise HTTPException(status_code=409, detail="fasting_totals_conflict") from error
    return FastingResponse(
        fasting_missed_days=result.missed_after,
        fasting_completed_days=result.completed_after,
        fasting_remaining_days=result.remaining_after,
    )


@router.patch("", response_model=FastingResponse)
async def update_fasting(payload: FastingUpdateRequest, user: User = Depends(get_current_user)):
    return await _adjust(user, "completed", payload.change)


@router.post("/missed", response_model=FastingResponse)
async def set_missed_days(payload: FastingUpdateRequest, user: User = Depends(get_current_user)):
    return await _adjust(user, "missed", payload.change)
