async def test_get_profile_returns_defaults_for_a_fresh_user(authed_client):
    client, telegram_id = authed_client

    response = client.get("/api/profile")

    assert response.status_code == 200
    body = response.json()
    assert body["telegram_id"] == telegram_id
    assert body["is_registered"] is False
    assert body["language_code"] == "ru"


async def test_patch_profile_updates_basic_fields(authed_client):
    client, _ = authed_client

    response = client.patch("/api/profile", json={"gender": "male", "city": "Казань"})

    assert response.status_code == 200
    body = response.json()
    assert body["gender"] == "male"
    assert body["city"] == "Казань"


async def test_complete_registration_marks_user_registered(authed_client):
    client, _ = authed_client

    response = client.post("/api/profile/complete-registration", json={
        "gender": "male",
        "birth_date": "2000-01-01",
        "city": "Казань",
        "prayer_start_date": "2020-01-01",
        "adult_date": "2012-01-01",
    })

    assert response.status_code == 200
    body = response.json()
    assert body["is_registered"] is True
    assert body["prayer_start_date"] == "2020-01-01"


async def test_update_notifications_toggle(authed_client):
    client, _ = authed_client

    response = client.patch("/api/profile/notifications", json={"enabled": False})

    assert response.status_code == 200
    assert response.json()["notifications_enabled"] is False


async def test_update_language_accepts_supported_code(authed_client):
    client, _ = authed_client

    response = client.patch("/api/profile/language", json={"language_code": "tt"})

    assert response.status_code == 200
    assert response.json()["language_code"] == "tt"


async def test_update_language_rejects_unsupported_code(authed_client):
    client, _ = authed_client

    response = client.patch("/api/profile/language", json={"language_code": "fr"})

    assert response.status_code == 400


async def test_profile_requires_authentication(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.get("/api/profile")

    assert response.status_code == 401
