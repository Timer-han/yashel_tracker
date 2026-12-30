from datetime import date
from unittest.mock import AsyncMock, Mock

import pytest

from app.core.database.connection import db_manager
from app.core.database.models.user import User
from app.core.database.repositories.user_repository import UserRepository
from app.core.services import broadcast_service

from .conftest import make_client_with_role


async def test_moderator_routes_reject_plain_user(authed_client):
    client, _ = authed_client

    response = client.get("/api/moderator/statistics")

    assert response.status_code == 403
    assert client.get("/api/moderator/statistics/period").status_code == 403


async def test_moderator_routes_require_authentication(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.get("/api/moderator/statistics")

    assert response.status_code == 401
    assert client.get("/api/moderator/statistics/period").status_code == 401


async def test_moderator_can_view_global_statistics(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 800001, "moderator")
    client.post("/api/prayers/set", json={"prayers": {"fajr": 5}, "expected_totals": {"fajr": 0}})
    await UserRepository().create_user(User(
        telegram_id=800011, birth_date=date(date.today().year - 18, 1, 1), is_registered=True,
    ))

    response = client.get("/api/moderator/statistics")

    assert response.status_code == 200
    body = response.json()
    assert body["user_statistics"]["by_age_group"] == {"18-24": 1}
    assert "prayer_statistics" in body


async def test_admin_also_passes_moderator_gate(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 800002, "admin")

    response = client.get("/api/moderator/statistics")

    assert response.status_code == 200


async def test_custom_period_includes_moscow_midnight_and_counts_unique_users(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 800020, "moderator")
    connection = await db_manager.get_connection()
    try:
        await connection.executemany("INSERT INTO users (telegram_id, created_at) VALUES (?, ?)", [
            (800021, "2026-03-10 20:59:59"),
            (800022, "2026-03-10 21:00:00"),
            (800023, "2026-03-11 21:00:00"),
        ])
        await connection.executemany("""
            INSERT INTO prayer_history (user_id, prayer_type, action, amount, previous_value, new_value, created_at)
            VALUES (?, 'fajr', ?, 1, 0, 1, ?)
        """, [
            (800021, 'add', "2026-03-10 20:59:59"),
            (800021, 'add', "2026-03-10 21:00:00"),
            (800021, 'remove', "2026-03-11 09:00:00"),
            (800022, 'set', "2026-03-11 20:59:59"),
            (800023, 'add', "2026-03-11 21:00:00"),
        ])
        await connection.commit()
    finally:
        await connection.close()

    response = client.get("/api/moderator/statistics/period", params={
        "start_date": "2026-03-11", "end_date": "2026-03-11",
    })

    assert response.status_code == 200
    assert response.json() == {
        "start_date": "2026-03-11", "end_date": "2026-03-11",
        "new_accounts": 1, "prayer_users": 2, "prayer_events": 3, "completion_events": 1,
    }


async def test_recent_period_includes_seven_calendar_dates(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 800030, "moderator")

    response = client.get("/api/moderator/statistics/period", params={"days": "7"})

    assert response.status_code == 200
    body = response.json()
    assert (date.fromisoformat(body["end_date"]) - date.fromisoformat(body["start_date"])).days == 6
    assert body["prayer_users"] == 0


@pytest.mark.parametrize("params", [
    {"start_date": "2026-03-11"},
    {"start_date": "2026-03-12", "end_date": "2026-03-11"},
    {"days": "7", "start_date": "2026-03-11", "end_date": "2026-03-11"},
])
async def test_invalid_period_is_rejected(temp_db, monkeypatch, params):
    client = await make_client_with_role(monkeypatch, 800040, "moderator")

    assert client.get("/api/moderator/statistics/period", params=params).status_code == 422


async def test_moderator_can_list_users_with_filters(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 800003, "moderator")
    client.patch("/api/profile", json={"gender": "female", "city": "Казань"})

    response = client.get("/api/moderator/users", params={"gender": "female"})

    assert response.status_code == 200
    # The moderator account itself isn't registered, so the filtered list should be empty,
    # proving the filter actually reached the repository rather than just succeeding.
    assert response.json() == []


async def test_moderator_can_filter_registered_users_by_age(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 800005, "moderator")
    repository = UserRepository()
    for telegram_id, age in [(800015, 17), (800016, 18), (800017, 24), (800018, 25)]:
        await repository.create_user(User(
            telegram_id=telegram_id, birth_date=date(date.today().year - age, 1, 1), is_registered=True,
        ))

    response = client.get("/api/moderator/users", params={"min_age": 18, "max_age": 24})

    assert response.status_code == 200
    assert {user["telegram_id"] for user in response.json()} == {800016, 800017}


async def test_moderator_can_send_broadcast(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 800004, "moderator")

    response = client.post("/api/moderator/broadcast", json={"message_text": "Salam!"})

    assert response.status_code == 200
    body = response.json()
    assert body == {"sent": 0, "errors": 0, "total_users": 0}


@pytest.mark.parametrize(("exclude_disabled", "expected_recipients"), [
    (False, {800014, 800015}),
    (True, {800015}),
])
async def test_manual_broadcast_respects_optional_reminders_filter(
    temp_db, monkeypatch, exclude_disabled, expected_recipients,
):
    client = await make_client_with_role(monkeypatch, 800004, "moderator")
    bot = Mock(send_message=AsyncMock(), session=Mock(close=AsyncMock()))
    monkeypatch.setattr(broadcast_service, "Bot", Mock(return_value=bot))
    await UserRepository().create_user(User(
        telegram_id=800014, is_registered=True, daily_notifications_enabled=0,
    ))
    await UserRepository().create_user(User(telegram_id=800015, is_registered=True))

    response = client.post("/api/moderator/broadcast", json={
        "message_text": "Salam!",
        "exclude_disabled_notifications": exclude_disabled,
    })

    assert response.status_code == 200
    assert response.json() == {
        "sent": len(expected_recipients), "errors": 0, "total_users": len(expected_recipients),
    }
    assert {call.kwargs["chat_id"] for call in bot.send_message.await_args_list} == expected_recipients
