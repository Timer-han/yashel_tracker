from typing import List, Optional

from fastapi import APIRouter, Depends

from ...core.config import config
from ...core.database.repositories.user_repository import UserRepository
from ...core.services.broadcast_service import BroadcastService
from ...core.services.statistics_service import StatisticsService
from ..deps import require_role
from ..schemas.moderator import BroadcastRequest, BroadcastResult, GlobalStatisticsResponse, UserListItem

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
