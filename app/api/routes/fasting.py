from fastapi import APIRouter, Depends

from ...core.database.models.user import User
from ...core.database.repositories.user_repository import UserRepository
from ...core.services.fasting_calculation_service import FastingCalculationService
from ..deps import get_current_user
from ..schemas.fasting import (
    FastingCalcBetweenDatesRequest,
    FastingCalcByYearsRequest,
    FastingCalcResponse,
    FastingResponse,
    FastingUpdateRequest,
)

router = APIRouter(prefix="/fasting", tags=["fasting"])

_fasting_calc_service = FastingCalculationService()
_user_repo = UserRepository()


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


@router.patch("", response_model=FastingResponse)
async def update_fasting(payload: FastingUpdateRequest, user: User = Depends(get_current_user)):
    new_completed = max(0, user.fasting_completed_days + payload.change)
    await _user_repo.update_user(telegram_id=user.telegram_id, fasting_completed_days=new_completed)

    updated = await _user_repo.get_user_by_telegram_id(user.telegram_id)
    return _user_to_response(updated)


@router.post("/missed", response_model=FastingResponse)
async def set_missed_days(payload: FastingUpdateRequest, user: User = Depends(get_current_user)):
    new_missed = max(0, user.fasting_missed_days + payload.change)
    await _user_repo.update_user(telegram_id=user.telegram_id, fasting_missed_days=new_missed)

    updated = await _user_repo.get_user_by_telegram_id(user.telegram_id)
    return _user_to_response(updated)
