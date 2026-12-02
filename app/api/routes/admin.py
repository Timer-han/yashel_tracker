from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from ...core.config import config
from ...core.database.models.admin import Admin
from ...core.database.models.user import User
from ...core.database.repositories.admin_repository import AdminRepository
from ...core.database.repositories.user_repository import UserRepository
from ..deps import get_current_user, require_role
from ..schemas.admin import AddAdminRequest, AdminItem

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_role(config.Roles.ADMIN))],
)

_admin_repo = AdminRepository()
_user_repo = UserRepository()


def _to_item(admin: Admin) -> AdminItem:
    return AdminItem(
        telegram_id=admin.telegram_id, role=admin.role, added_by=admin.added_by, is_active=admin.is_active
    )


@router.get("/admins", response_model=List[AdminItem])
async def list_admins():
    admins = await _admin_repo.get_all_admins()
    return [_to_item(a) for a in admins]


@router.post("/admins", response_model=AdminItem)
async def add_admin(payload: AddAdminRequest, current_user: User = Depends(get_current_user)):
    if payload.role not in (config.Roles.ADMIN, config.Roles.MODERATOR):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="invalid_role")

    existing = await _admin_repo.get_admin(payload.telegram_id)
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="already_an_admin")

    new_admin = Admin(telegram_id=payload.telegram_id, role=payload.role, added_by=current_user.telegram_id)
    await _admin_repo.add_admin(new_admin)
    await _user_repo.update_user(telegram_id=payload.telegram_id, role=payload.role)

    return _to_item(new_admin)


@router.delete("/admins/{telegram_id}")
async def remove_admin(telegram_id: int, current_user: User = Depends(get_current_user)):
    if telegram_id == current_user.telegram_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="cannot_remove_self")

    existing = await _admin_repo.get_admin(telegram_id)
    if not existing:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="not_an_admin")

    await _admin_repo.remove_admin(telegram_id)
    await _user_repo.update_user(telegram_id=telegram_id, role=config.Roles.USER)

    return {"ok": True}
