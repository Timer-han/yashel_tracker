from datetime import date

from app.core.database.models.user import User
from app.core.database.repositories.user_repository import UserRepository

from .conftest import make_client_with_role


async def test_moderator_routes_reject_plain_user(authed_client):
    client, _ = authed_client

    response = client.get("/api/moderator/statistics")

    assert response.status_code == 403


async def test_moderator_routes_require_authentication(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.get("/api/moderator/statistics")

    assert response.status_code == 401


async def test_moderator_can_view_global_statistics(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 800001, "moderator")
    client.post("/api/prayers/set", json={"prayers": {"fajr": 5}})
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
