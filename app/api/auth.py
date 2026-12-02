import hashlib
import hmac
import secrets
import time
from typing import Optional

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from ..core.config import config

SESSION_COOKIE_NAME = "yashel_session"
SESSION_MAX_AGE_SECONDS = 30 * 24 * 3600  # ~30 дней
WIDGET_AUTH_MAX_AGE_SECONDS = 24 * 3600  # защита от replay старых payload виджета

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


def create_session_token(telegram_id: int) -> str:
    return _serializer.dumps({"telegram_id": telegram_id})


def verify_session_token(token: str) -> Optional[int]:
    try:
        data = _serializer.loads(token, max_age=SESSION_MAX_AGE_SECONDS)
    except (BadSignature, SignatureExpired):
        return None
    return data.get("telegram_id")
