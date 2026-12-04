from .conftest import login, make_client_with_role


async def test_admin_routes_reject_moderator(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 810001, "moderator")

    response = client.get("/api/admin/admins")

    assert response.status_code == 403


async def test_admin_routes_reject_plain_user(authed_client):
    client, _ = authed_client

    response = client.get("/api/admin/admins")

    assert response.status_code == 403


async def test_admin_can_add_and_list_moderator(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 810002, "admin")

    add_response = client.post("/api/admin/admins", json={"telegram_id": 810003, "role": "moderator"})
    assert add_response.status_code == 200
    assert add_response.json()["role"] == "moderator"

    list_response = client.get("/api/admin/admins")
    assert list_response.status_code == 200
    telegram_ids = [a["telegram_id"] for a in list_response.json()]
    assert 810003 in telegram_ids
    await login(client, 810003)
    assert client.get("/api/auth/me").json()["role"] == "moderator"


async def test_adding_admin_syncs_user_role(temp_db, monkeypatch):
    from app.core.database.repositories.user_repository import UserRepository
    from app.core.services.user_service import UserService
    client = await make_client_with_role(monkeypatch, 810004, "admin")
    await UserService().get_or_create_user(telegram_id=810005)  # target must already exist, like a real bot user

    client.post("/api/admin/admins", json={"telegram_id": 810005, "role": "moderator"})

    promoted = await UserRepository().get_user_by_telegram_id(810005)
    assert promoted.role == "moderator"


async def test_cannot_add_duplicate_admin(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 810006, "admin")
    client.post("/api/admin/admins", json={"telegram_id": 810007, "role": "moderator"})

    response = client.post("/api/admin/admins", json={"telegram_id": 810007, "role": "moderator"})

    assert response.status_code == 409


async def test_cannot_remove_self(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 810008, "admin")

    response = client.delete("/api/admin/admins/810008")

    assert response.status_code == 400


async def test_remove_admin_demotes_user_role(temp_db, monkeypatch):
    from app.core.database.repositories.user_repository import UserRepository
    from app.core.services.user_service import UserService
    client = await make_client_with_role(monkeypatch, 810009, "admin")
    await UserService().get_or_create_user(telegram_id=810010)
    client.post("/api/admin/admins", json={"telegram_id": 810010, "role": "moderator"})

    response = client.delete("/api/admin/admins/810010")

    assert response.status_code == 200
    demoted = await UserRepository().get_user_by_telegram_id(810010)
    assert demoted.role == "user"
    assert client.delete("/api/admin/admins/810010").status_code == 404

    response = client.post("/api/admin/admins", json={"telegram_id": 810010, "role": "admin"})
    assert response.status_code == 200
    assert (await UserRepository().get_user_by_telegram_id(810010)).role == "admin"
    assert client.get("/api/admin/admins").json()[0]["role"] == "admin"


async def test_remove_unknown_admin_returns_404(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 810011, "admin")

    response = client.delete("/api/admin/admins/999999")

    assert response.status_code == 404
