async def test_calculate_between_dates_is_public(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.post("/api/fasting/calculate/between-dates", json={
        "start_date": "2010-01-01",
        "end_date": "2020-01-01",
    })

    assert response.status_code == 200
    body = response.json()
    assert body["years"] == 10
    assert body["fasting_days"] == 300


async def test_calculate_by_years(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.post("/api/fasting/calculate/by-years", json={"years": 5})

    assert response.status_code == 200
    assert response.json()["fasting_days"] == 150


async def test_get_fasting_defaults_to_zero(authed_client):
    client, _ = authed_client

    response = client.get("/api/fasting")

    assert response.status_code == 200
    assert response.json() == {
        "fasting_missed_days": 0,
        "fasting_completed_days": 0,
        "fasting_remaining_days": 0,
    }


async def test_set_missed_then_complete_some_days(authed_client):
    client, _ = authed_client

    client.post("/api/fasting/missed", json={"change": 100})
    response = client.patch("/api/fasting", json={"change": 30})

    assert response.status_code == 200
    body = response.json()
    assert body["fasting_missed_days"] == 100
    assert body["fasting_completed_days"] == 30
    assert body["fasting_remaining_days"] == 70


async def test_completed_days_cannot_go_negative(authed_client):
    client, _ = authed_client

    response = client.patch("/api/fasting", json={"change": -5})

    assert response.status_code == 200
    assert response.json()["fasting_completed_days"] == 0


async def test_fasting_get_requires_authentication(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.get("/api/fasting")

    assert response.status_code == 401
