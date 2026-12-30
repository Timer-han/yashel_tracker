from fastapi import APIRouter, Depends, HTTPException

from ...core.config import config
from ...core.ramadan import PERIODS
from ...core.database.repositories.calendar_repository import fasting_calendar, prayer_days
from ...core.database.repositories.fasting_repository import FastingConflict, FastingRepository
from ...core.database.models.user import User
from ...core.database.repositories.prayer_history_repository import PrayerHistoryRepository
from ...core.services.prayer_service import PrayerService
from ..deps import get_current_user
from ..schemas.statistics import CalendarEdit, ExportResponse, UserStatisticsResponse
from ..schemas.user import ProfileResponse

router = APIRouter(prefix="/statistics", tags=["statistics"])

_prayer_service = PrayerService()
_history_repo = PrayerHistoryRepository()

# PrayerService.get_user_statistics() keys its per-prayer breakdown by the bot's
# Russian display label (config.PRAYER_TYPES.get(...)), since that's what the bot
# renders directly. The web API instead returns the canonical code (e.g. "fajr"),
# so the frontend can localize the label itself -- this reverses that lookup.
_LABEL_TO_CODE = {label: code for code, label in config.PRAYER_TYPES.items()}


@router.get("/me", response_model=UserStatisticsResponse)
async def my_statistics(user: User = Depends(get_current_user)):
    stats = await _prayer_service.get_user_statistics(user.telegram_id)
    stats["prayers"] = {
        _LABEL_TO_CODE.get(label, label): counts for label, counts in stats["prayers"].items()
    }
    return UserStatisticsResponse(**stats)


@router.get("/export", response_model=ExportResponse)
async def export_my_data(user: User = Depends(get_current_user)):
    prayers = await _prayer_service.get_user_prayers(user.telegram_id)
    history = await _history_repo.get_user_history(user.telegram_id, limit=10_000)

    return ExportResponse(
        fasting_calendar=await fasting_calendar(user.telegram_id),
        fasting_history=await FastingRepository().history(user.telegram_id, limit=-1),
        profile=ProfileResponse.from_user(user).model_dump(mode="json"),
        prayers=[
            {
                "prayer_type": p.prayer_type,
                "total_missed": p.total_missed,
                "completed": p.completed,
                "remaining": p.remaining,
            }
            for p in prayers
        ],
        history=[
            {
                "prayer_type": h.prayer_type,
                "created_at": h.created_at,
                "action": h.action,
                "amount": h.amount,
                "previous_value": h.previous_value,
                "new_value": h.new_value,
                "comment": h.comment,
            }
            for h in history
        ],
    )


@router.get("/calendar")
async def get_calendar(user: User = Depends(get_current_user)):
    return {"periods": PERIODS, "fasting": await fasting_calendar(user.telegram_id), "prayers": await prayer_days(user.telegram_id)}


@router.get("/fasting-calendar")
async def get_fast_calendar(user: User = Depends(get_current_user)):
    return {"periods": PERIODS, "fasting": await fasting_calendar(user.telegram_id)}


@router.put("/calendar")
async def edit_calendar(payload: CalendarEdit, user: User = Depends(get_current_user)):
    try:
        return await fasting_calendar(user.telegram_id, payload)
    except FastingConflict as error:
        raise HTTPException(409, str(error) or "calendar_conflict") from error
