import json

from fastapi import APIRouter, Depends, HTTPException, status

from ...core.database.models.user import User
from ...core.database.repositories.user_repository import UserRepository
from ...core.services.user_service import UserService
from ..deps import get_current_user
from ..schemas.user import (
    CompleteRegistration,
    LanguageUpdate,
    NotificationsUpdate,
    ProfileResponse,
    ProfileUpdate,
)

router = APIRouter(prefix="/profile", tags=["profile"])

_user_service = UserService()
_user_repo = UserRepository()

SUPPORTED_LANGUAGES = {"ru", "tt", "en"}


@router.get("", response_model=ProfileResponse)
async def get_profile(user: User = Depends(get_current_user)):
    return ProfileResponse.from_user(user)


@router.patch("", response_model=ProfileResponse)
async def update_profile(payload: ProfileUpdate, user: User = Depends(get_current_user)):
    updates = payload.model_dump(exclude_none=True)
    if updates:
        await _user_repo.update_user(telegram_id=user.telegram_id, **updates)

    updated = await _user_repo.get_user_by_telegram_id(user.telegram_id)
    return ProfileResponse.from_user(updated)


@router.post("/complete-registration", response_model=ProfileResponse)
async def complete_registration(payload: CompleteRegistration, user: User = Depends(get_current_user)):
    await _user_service.complete_registration(
        telegram_id=user.telegram_id,
        gender=payload.gender,
        birth_date=payload.birth_date,
        city=payload.city,
        prayer_start_date=payload.prayer_start_date,
        adult_date=payload.adult_date,
        hayd_average_days=payload.hayd_average_days,
        childbirth_count=payload.childbirth_count,
        childbirth_data=json.dumps(payload.childbirth_data) if payload.childbirth_data else None,
    )

    updated = await _user_repo.get_user_by_telegram_id(user.telegram_id)
    return ProfileResponse.from_user(updated)


@router.patch("/notifications", response_model=ProfileResponse)
async def update_notifications(payload: NotificationsUpdate, user: User = Depends(get_current_user)):
    await _user_service.set_notifications(user.telegram_id, payload.enabled)

    updated = await _user_repo.get_user_by_telegram_id(user.telegram_id)
    return ProfileResponse.from_user(updated)


@router.patch("/language", response_model=ProfileResponse)
async def update_language(payload: LanguageUpdate, user: User = Depends(get_current_user)):
    if payload.language_code not in SUPPORTED_LANGUAGES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="unsupported_language")

    await _user_repo.update_user(telegram_id=user.telegram_id, language_code=payload.language_code)

    updated = await _user_repo.get_user_by_telegram_id(user.telegram_id)
    return ProfileResponse.from_user(updated)
