from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from ...core.config import config
from ...core.database.models.user import User
from ...core.services.user_service import UserService
from ...core.services.weblogin_service import WebLoginService
from ..auth import (
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    create_session_token,
    verify_telegram_mini_app_data,
    verify_telegram_widget_payload,
)
from ..deps import get_current_user
from ..schemas.auth import AuthUserResponse, TelegramMiniAppAuth, TelegramWidgetAuth, WebLoginCodeVerify

router = APIRouter(prefix="/auth", tags=["auth"])

_user_service = UserService()
_weblogin_service = WebLoginService()


def _user_to_response(user: User) -> AuthUserResponse:
    return AuthUserResponse(
        telegram_id=user.telegram_id,
        username=user.username,
        is_registered=user.is_registered,
        role=user.role,
        language_code=user.language_code,
    )


def _set_session_cookie(response: Response, telegram_id: int) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=create_session_token(telegram_id),
        httponly=True,
        secure=not config.DEBUG,
        samesite="lax",
        max_age=SESSION_MAX_AGE_SECONDS,
        path="/",
    )


@router.post("/telegram-widget", response_model=AuthUserResponse)
async def telegram_widget_login(payload: TelegramWidgetAuth, response: Response):
    if not verify_telegram_widget_payload(payload.model_dump(exclude_none=True)):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="invalid_telegram_signature")

    user = await _user_service.get_or_create_user(telegram_id=payload.id, username=payload.username)
    _set_session_cookie(response, user.telegram_id)
    return _user_to_response(user)


@router.post("/telegram-mini-app", response_model=AuthUserResponse)
async def telegram_mini_app_login(payload: TelegramMiniAppAuth, response: Response):
    identity = verify_telegram_mini_app_data(payload.init_data)
    if identity is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="invalid_telegram_mini_app_data")

    user = await _user_service.get_or_create_user(
        telegram_id=identity.id, username=identity.username, telegram_language_code=identity.language_code,
    )
    _set_session_cookie(response, user.telegram_id)
    return _user_to_response(user)


@router.post("/weblogin/verify", response_model=AuthUserResponse)
async def weblogin_verify(payload: WebLoginCodeVerify, request: Request, response: Response):
    retry_after = request.app.state.weblogin_limits.retry_after(request)
    if retry_after:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="too_many_weblogin_attempts",
            headers={"Retry-After": str(retry_after)},
        )

    telegram_id = await _weblogin_service.verify_code(payload.code)
    if telegram_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="invalid_or_expired_code")

    user = await _user_service.get_or_create_user(telegram_id=telegram_id)
    _set_session_cookie(response, user.telegram_id)
    return _user_to_response(user)


@router.get("/me", response_model=AuthUserResponse)
async def me(user: User = Depends(get_current_user)):
    return _user_to_response(user)


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return {"ok": True}
