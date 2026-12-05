import hashlib
import hmac
import re
import secrets
import time
from typing import Optional
from urllib.parse import parse_qsl

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from ..core.config import config
from .schemas.auth import TelegramMiniAppUser

SESSION_COOKIE_NAME = "yashel_session"
SESSION_MAX_AGE_SECONDS = 30 * 24 * 3600  # ~30 дней
WIDGET_AUTH_MAX_AGE_SECONDS = 24 * 3600  # защита от replay старых payload виджета
MINI_APP_AUTH_MAX_AGE_SECONDS = 300
MINI_APP_AUTH_CLOCK_SKEW_SECONDS = 30

_serializer = URLSafeTimedSerializer(
    config.SESSION_SECRET_KEY or secrets.token_urlsafe(32), salt="yashel-web-session"
)


def verify_telegram_widget_payload(data: dict) -> bool:
    """Проверка подписи Telegram Login Widget.

    Алгоритм Telegram: secret_key = SHA256(bot_token),
    hash = HMAC-SHA256(secret_key, data_check_string), где data_check_string --
    все поля payload кроме hash, отсортированные по ключу и склеенные как "key=value".
    """
    received_hash = data.get("hash")
    if not received_hash:
        return False

    payload = {k: v for k, v in data.items() if k != "hash"}
    data_check_string = "\n".join(f"{k}={payload[k]}" for k in sorted(payload.keys()))

    secret_key = hashlib.sha256(config.BOT_TOKEN.encode()).digest()
    computed_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(computed_hash, str(received_hash)):
        return False

    auth_date = payload.get("auth_date")
    if auth_date is None:
        return False
    if time.time() - int(auth_date) > WIDGET_AUTH_MAX_AGE_SECONDS:
        return False

    return True


def verify_telegram_mini_app_data(init_data: str) -> TelegramMiniAppUser | None:
    if not config.BOT_TOKEN:
        return None

    try:
        fields = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True, errors="strict")
    except ValueError:
        return None

    data = dict(fields)
    if len(data) != len(fields) or any(
        not re.fullmatch(r"[A-Za-z0-9_]+", key) or "\n" in value or "\r" in value
        for key, value in fields
    ):
        return None

    received_hash = data.pop("hash", "")
    if not re.fullmatch(r"[0-9a-f]{64}", received_hash):
        return None

    # Telegram Mini Apps uses a different signing key derivation from the Login Widget.
    secret = hmac.digest(b"WebAppData", config.BOT_TOKEN.encode(), "sha256")
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(data.items()))
    expected_hash = hmac.digest(secret, check_string.encode(), "sha256").hex()
    if not hmac.compare_digest(received_hash, expected_hash):
        return None

    try:
        age = int(time.time()) - int(data["auth_date"])
        if not -MINI_APP_AUTH_CLOCK_SKEW_SECONDS <= age <= MINI_APP_AUTH_MAX_AGE_SECONDS:
            return None
        return TelegramMiniAppUser.model_validate_json(data["user"])
    except (KeyError, ValueError):
        return None


def create_session_token(telegram_id: int) -> str:
    return _serializer.dumps({"telegram_id": telegram_id})


def verify_session_token(token: str) -> Optional[int]:
    try:
        data = _serializer.loads(token, max_age=SESSION_MAX_AGE_SECONDS)
    except (BadSignature, SignatureExpired):
        return None
    return data.get("telegram_id")
