import hashlib
import hmac
import time
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api import create_api_app
from app.core.config import config
from app.core.database.connection import db_manager
from app.core.database.models.user import User
from app.core.database.repositories.user_repository import UserRepository

TEST_BOT_TOKEN = "test-bot-token"


def sign_widget_payload(bot_token: str, **fields) -> dict:
    """Builds a Telegram Login Widget payload signed exactly the way Telegram would."""
    data_check_string = "\n".join(f"{k}={fields[k]}" for k in sorted(fields.keys()))
    secret_key = hashlib.sha256(bot_token.encode()).digest()
    computed_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    return {**fields, "hash": computed_hash}


def make_client(monkeypatch, bot_token: str = TEST_BOT_TOKEN) -> TestClient:
    monkeypatch.setattr(config, "BOT_TOKEN", bot_token)
    app = create_api_app(bot=MagicMock())
    # https base_url so the client's cookie jar honors our Secure-flagged session cookie
    # (matching real deployment, where the site is always served over HTTPS).
    return TestClient(app, base_url="https://testserver")


async def login(client, telegram_id: int) -> None:
    payload = sign_widget_payload(TEST_BOT_TOKEN, id=telegram_id, auth_date=int(time.time()))
    response = client.post("/api/auth/telegram-widget", json=payload)
    assert response.status_code == 200


@pytest.fixture
async def authed_client(temp_db, monkeypatch):
    """A TestClient already logged in (via the Telegram widget flow) as a fresh user."""
    await db_manager.initialize_database()
    client = make_client(monkeypatch)
    telegram_id = 900001

    await login(client, telegram_id)

    return client, telegram_id


async def make_client_with_role(monkeypatch, telegram_id: int, role: str):
    """A TestClient logged in as a user pre-created with the given role (user/moderator/admin)."""
    await db_manager.initialize_database()
    await UserRepository().create_user(User(telegram_id=telegram_id, username=f"role_{role}", role=role))

    client = make_client(monkeypatch)
    await login(client, telegram_id)

    return client
