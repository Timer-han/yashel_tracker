from typing import Optional

from fastapi import Cookie, Depends, HTTPException, status

from ..core.database.models.user import User
from ..core.database.repositories.user_repository import UserRepository
from .auth import SESSION_COOKIE_NAME, verify_session_token

_user_repo = UserRepository()


async def get_current_user(
    session_token: Optional[str] = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> User:
    if not session_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="not_authenticated")

    telegram_id = verify_session_token(session_token)
    if telegram_id is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="invalid_or_expired_session")

    user = await _user_repo.get_user_by_telegram_id(telegram_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="user_not_found")

    return user


def require_role(*roles: str):
    """Зависимость-фабрика: пропускает только пользователей с одной из указанных ролей"""

    async def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="insufficient_role")
        return user

    return dependency
