async def test_my_statistics_reflects_tracked_prayers(authed_client):
    client, _ = authed_client
    client.post("/api/prayers/set", json={"prayers": {"fajr": 50, "zuhr": 50}, "expected_totals": {"fajr": 0, "zuhr": 0}})
    client.patch("/api/prayers/fajr", json={"change": 10})

    response = client.get("/api/statistics/me")

    assert response.status_code == 200
    body = response.json()
    assert body["total_missed"] == 100
    assert body["total_completed"] == 10
    assert body["total_remaining"] == 90


async def test_my_statistics_keys_per_prayer_breakdown_by_canonical_code(authed_client):
    """The API must return codes like "fajr", not the bot's Russian label "Фаджр" --
    the frontend's own i18n catalog is responsible for localizing the display name."""
    client, _ = authed_client
    client.post("/api/prayers/set", json={"prayers": {"fajr": 50}, "expected_totals": {"fajr": 0}})

    response = client.get("/api/statistics/me")

    assert response.status_code == 200
    assert "fajr" in response.json()["prayers"]
    assert "Фаджр" not in response.json()["prayers"]


async def test_export_includes_profile_prayers_and_history(authed_client):
    client, telegram_id = authed_client
    client.post("/api/prayers/set", json={"prayers": {"asr": 20}, "expected_totals": {"asr": 0}})

    response = client.get("/api/statistics/export")

    assert response.status_code == 200
    body = response.json()
    assert body["profile"]["telegram_id"] == telegram_id
    assert any(p["prayer_type"] == "asr" for p in body["prayers"])
    assert any(h["action"] == "set" for h in body["history"])


async def test_statistics_requires_authentication(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.get("/api/statistics/me")

    assert response.status_code == 401
