import hmac
import json
import time
from urllib.parse import urlencode

import pytest

from app.api import weblogin_limits
from app.core.config import config
from app.core.database.connection import db_manager
from app.core.services.user_service import UserService
from app.core.services.weblogin_service import WebLoginService

from .conftest import TEST_BOT_TOKEN, make_client, sign_widget_payload


def signed_mini_app_data(auth_date: int, **user) -> str:
    fields = {
        "auth_date": str(auth_date),
        "query_id": "mini-app-launch",
        "signature": "telegram-ed25519-signature-field",
        "user": json.dumps(user, ensure_ascii=False, separators=(",", ":")),
    }
    canonical = "\n".join(f"{name}={fields[name]}" for name in sorted(fields))
    secret = hmac.new(b"WebAppData", TEST_BOT_TOKEN.encode(), "sha256").digest()
    fields["hash"] = hmac.new(secret, canonical.encode(), "sha256").hexdigest()
    return urlencode(fields)


async def test_mini_app_login_creates_session_for_existing_profile(temp_db, monkeypatch):
    await db_manager.initialize_database()
    service = UserService()
    await service.get_or_create_user(telegram_id=3200000001, telegram_language_code="tt")
    await service.complete_registration(telegram_id=3200000001, gender="male")
    client = make_client(monkeypatch)
    data = signed_mini_app_data(int(time.time()), id=3200000001, first_name="Ильяс", language_code="ru")

    response = client.post("/api/auth/telegram-mini-app", json={"init_data": data})

    assert response.status_code == 200
    assert response.json()["is_registered"] is True
    assert response.json()["language_code"] == "tt"
    assert "HttpOnly" in response.headers["Set-Cookie"]
    assert client.get("/api/auth/me").json()["telegram_id"] == 3200000001


async def test_mini_app_login_creates_new_profile_with_telegram_language(temp_db, monkeypatch):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)
    data = signed_mini_app_data(int(time.time()), id=333, username="mini_app_user", language_code="en-US")

    response = client.post("/api/auth/telegram-mini-app", json={"init_data": data})

    assert response.status_code == 200
    assert response.json() == {
        "telegram_id": 333, "username": "mini_app_user", "is_registered": False,
        "role": "user", "language_code": "en",
    }


@pytest.mark.parametrize("failure", ["tampered", "duplicate", "stale", "future", "invalid_user"])
async def test_mini_app_login_rejects_invalid_data(temp_db, monkeypatch, failure):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)
    now = int(time.time())
    date = now + {"stale": -301, "future": 60}.get(failure, 0)
    data = signed_mini_app_data(date, id="333" if failure == "invalid_user" else 333)
    if failure == "tampered":
        data = data.replace("333", "999", 1)
    if failure == "duplicate":
        data += "&user=other"

    response = client.post("/api/auth/telegram-mini-app", json={"init_data": data})

    assert response.status_code == 401
    assert "yashel_session" not in response.cookies


async def test_telegram_widget_login_with_valid_signature_sets_cookie_and_creates_user(temp_db, monkeypatch):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)

    payload = sign_widget_payload(
        TEST_BOT_TOKEN, id=555, first_name="Ivan", username="ivanovich", auth_date=int(time.time())
    )

    response = client.post("/api/auth/telegram-widget", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["telegram_id"] == 555
    assert body["username"] == "ivanovich"
    assert body["is_registered"] is False
    assert "yashel_session" in response.cookies


async def test_telegram_widget_login_rejects_tampered_hash(temp_db, monkeypatch):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)

    payload = sign_widget_payload(TEST_BOT_TOKEN, id=556, auth_date=int(time.time()))
    payload["id"] = 999  # tamper with the payload after signing

    response = client.post("/api/auth/telegram-widget", json=payload)

    assert response.status_code == 401


async def test_telegram_widget_login_rejects_stale_auth_date(temp_db, monkeypatch):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)

    two_days_ago = int(time.time()) - 2 * 24 * 3600
    payload = sign_widget_payload(TEST_BOT_TOKEN, id=557, auth_date=two_days_ago)

    response = client.post("/api/auth/telegram-widget", json=payload)

    assert response.status_code == 401


async def test_weblogin_verify_with_valid_code_sets_cookie(temp_db, monkeypatch):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)

    await UserService().get_or_create_user(telegram_id=700)
    code = await WebLoginService().generate_code(telegram_id=700)

    response = client.post("/api/auth/weblogin/verify", json={"code": code})

    assert response.status_code == 200
    assert response.json()["telegram_id"] == 700
    assert "yashel_session" in response.cookies


async def test_weblogin_verify_rejects_invalid_code(temp_db, monkeypatch):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)

    response = client.post("/api/auth/weblogin/verify", json={"code": "000000"})

    assert response.status_code == 404


async def test_weblogin_code_is_single_use(temp_db, monkeypatch):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)

    await UserService().get_or_create_user(telegram_id=701)
    code = await WebLoginService().generate_code(telegram_id=701)

    first = client.post("/api/auth/weblogin/verify", json={"code": code})
    second = client.post("/api/auth/weblogin/verify", json={"code": code})

    assert first.status_code == 200
    assert second.status_code == 404


async def test_weblogin_limit_ignores_untrusted_client_headers_and_expires(temp_db, monkeypatch):
    await db_manager.initialize_database()
    monkeypatch.setattr(config, "TRUST_WEBLOGIN_CLIENT_IP", False)
    now = 100.0
    monkeypatch.setattr(weblogin_limits, "monotonic", lambda: now)
    client = make_client(monkeypatch)

    route = "/api/auth/weblogin/verify"
    for i in range(8):
        response = client.post(route, json={"code": "000000"}, headers={"X-Yashel-Client-IP": f"192.0.2.{i}"})
        assert response.status_code == 404

    response = client.post(route, json={"code": "000000"}, headers={"X-Yashel-Client-IP": "192.0.2.9"})
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "600"
    assert response.json()["detail"] == "too_many_weblogin_attempts"

    now += 600
    assert client.post(route, json={"code": "000000"}).status_code == 404


async def test_weblogin_limits_trusted_clients_and_total_attempts(temp_db, monkeypatch):
    await db_manager.initialize_database()
    monkeypatch.setattr(config, "TRUST_WEBLOGIN_CLIENT_IP", True)
    monkeypatch.setattr(weblogin_limits.WebLoginLimits, "CLIENT_LIMIT", 1)
    monkeypatch.setattr(weblogin_limits.WebLoginLimits, "TOTAL_LIMIT", 2)
    client = make_client(monkeypatch)
    route = "/api/auth/weblogin/verify"

    def try_from(ip):
        return client.post(route, json={"code": "000000"}, headers={"X-Yashel-Client-IP": ip})

    assert try_from("2001:db8:0:1::1").status_code == 404
    assert try_from("2001:db8:0:1::2").status_code == 429
    assert try_from("192.0.2.1").status_code == 404
    assert try_from("::ffff:192.0.2.1").status_code == 429
    assert try_from("192.0.2.2").status_code == 429


async def test_me_requires_a_session_cookie(temp_db, monkeypatch):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)

    response = client.get("/api/auth/me")

    assert response.status_code == 401


async def test_me_returns_current_user_with_valid_session(temp_db, monkeypatch):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)

    payload = sign_widget_payload(TEST_BOT_TOKEN, id=558, auth_date=int(time.time()))
    client.post("/api/auth/telegram-widget", json=payload)

    response = client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json()["telegram_id"] == 558


async def test_logout_clears_session_cookie(temp_db, monkeypatch):
    await db_manager.initialize_database()
    client = make_client(monkeypatch)

    payload = sign_widget_payload(TEST_BOT_TOKEN, id=559, auth_date=int(time.time()))
    client.post("/api/auth/telegram-widget", json=payload)
    client.post("/api/auth/logout")

    response = client.get("/api/auth/me")

    assert response.status_code == 401
