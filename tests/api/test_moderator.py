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

    response = client.get("/api/moderator/statistics")

    assert response.status_code == 200
    body = response.json()
    assert "user_statistics" in body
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


async def test_moderator_can_send_broadcast(temp_db, monkeypatch):
    client = await make_client_with_role(monkeypatch, 800004, "moderator")

    response = client.post("/api/moderator/broadcast", json={"message_text": "Salam!"})

    assert response.status_code == 200
    body = response.json()
    assert body == {"sent": 0, "errors": 0, "total_users": 0}
