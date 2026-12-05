from datetime import date
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status

from ...core.config import config
from ...core.database.repositories.user_repository import UserRepository
from ...core.services.broadcast_service import BroadcastService
from ...core.services.statistics_service import StatisticsService
from ..deps import require_role
from ..schemas.moderator import (
    BroadcastRequest, BroadcastResult, GlobalStatisticsResponse, PeriodStatisticsResponse, UserListItem,
)

router = APIRouter(
    prefix="/moderator",
    tags=["moderator"],
    dependencies=[Depends(require_role(config.Roles.MODERATOR, config.Roles.ADMIN))],
)

_stats_service = StatisticsService()
_broadcast_service = BroadcastService()
_user_repo = UserRepository()


@router.get("/statistics", response_model=GlobalStatisticsResponse)
async def global_statistics():
    stats = await _stats_service.get_global_statistics()
    return GlobalStatisticsResponse(**stats)


@router.get("/statistics/period", response_model=PeriodStatisticsResponse)
async def period_statistics(
    days: Literal["7", "30", "90"] | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
):
    if start_date is None and end_date is None:
        start_date, end_date = _stats_service.recent_dates(int(days or "30"))
    elif days is not None or start_date is None or end_date is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="invalid_statistics_period")

    try:
        return await _stats_service.get_period_statistics(start_date, end_date)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="invalid_statistics_period") from error


@router.get("/users", response_model=List[UserListItem])
async def list_users(
    gender: Optional[str] = None,
    city: Optional[str] = None,
    min_age: Optional[int] = None,
    max_age: Optional[int] = None,
):
    users = await _user_repo.get_users_by_filters(gender=gender, city=city, min_age=min_age, max_age=max_age)
    return [
        UserListItem(telegram_id=u.telegram_id, username=u.username, gender=u.gender, city=u.city)
        for u in users
    ]


@router.post("/broadcast", response_model=BroadcastResult)
async def broadcast(payload: BroadcastRequest):
    filters = {}
    if payload.gender:
        filters["gender"] = payload.gender
    if payload.city:
        filters["city"] = payload.city
    if payload.min_age is not None or payload.max_age is not None:
        filters["age_range"] = (payload.min_age or 0, payload.max_age or 150)

    result = await _broadcast_service.send_broadcast(
        message_text=payload.message_text,
        filters=filters,
        photo=payload.photo,
        video=payload.video,
        exclude_disabled_notifications=payload.exclude_disabled_notifications,
    )
    return BroadcastResult(**result)
