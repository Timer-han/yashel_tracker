import asyncio

from app.core.services.prayer_service import PrayerService


async def test_calculate_male_simple_is_public_and_pure(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.post("/api/prayers/calculate/male-simple", json={
        "maturity_date": "2020-01-01",
        "prayer_start_date": "2020-01-11",
    })

    assert response.status_code == 200
    counts = response.json()["counts"]
    assert counts["fajr"] == 10
    assert counts["zuhr_safar"] == 0


async def test_calculate_female_complex_excludes_hayd_days(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.post("/api/prayers/calculate/female-complex", json={
        "maturity_date": "2020-01-01",
        "prayer_start_date": "2021-01-01",
        "regular_cycle": True,
        "hayd_data": {"use_total": False, "average_hayd": 5},
    })

    assert response.status_code == 200
    assert response.json()["counts"]["fajr"] == 309


async def test_female_calculator_validates_pregnancy_events(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)
    payload = {
        "maturity_date": "2020-01-01", "prayer_start_date": "2021-01-01",
        "hayd_data": {"average_hayd": 5},
        "births_data": [{"date": "2020-06-01", "conception_date": "2019-09-05"}],
    }

    assert client.post("/api/prayers/calculate/female-complex", json=payload).status_code == 422
    payload["births_data"][0]["nifas_days"] = 40
    response = client.post("/api/prayers/calculate/female-complex", json=payload)
    assert response.status_code == 200
    assert response.json()["counts"]["fajr"] == 147


async def test_negative_prayer_debts_are_rejected(authed_client):
    client, _ = authed_client

    assert client.post("/api/prayers/set", json={"prayers": {"fajr": -1}}).status_code == 422
    assert client.post("/api/prayers/fajr/missed", json={"amount": -1}).status_code == 422
    assert client.get("/api/prayers").json() == []


async def test_set_then_get_prayers_round_trips(authed_client):
    client, _ = authed_client

    set_response = client.post("/api/prayers/set", json={"prayers": {"fajr": 100, "zuhr": 100}})
    assert set_response.status_code == 200

    get_response = client.get("/api/prayers")
    assert get_response.status_code == 200
    by_type = {p["prayer_type"]: p for p in get_response.json()}
    assert by_type["fajr"]["total_missed"] == 100
    assert by_type["fajr"]["remaining"] == 100


async def test_set_prayers_rejects_unknown_prayer_type(authed_client):
    client, _ = authed_client

    response = client.post("/api/prayers/set", json={"prayers": {"not_a_real_prayer": 10}})

    assert response.status_code == 400


async def test_patch_prayer_count_increments_completed(authed_client):
    client, _ = authed_client
    client.post("/api/prayers/set", json={"prayers": {"fajr": 50}})

    response = client.patch("/api/prayers/fajr", json={"change": 5})

    assert response.status_code == 200
    prayers = {p["prayer_type"]: p for p in client.get("/api/prayers").json()}
    assert prayers["fajr"]["completed"] == 5
    assert prayers["fajr"]["remaining"] == 45


async def test_patch_unknown_prayer_type_returns_400(authed_client):
    client, _ = authed_client

    response = client.patch("/api/prayers/not_a_real_prayer", json={"change": 1})

    assert response.status_code == 400


async def test_prayer_deltas_and_history_stay_consistent_under_concurrent_updates(authed_client):
    client, telegram_id = authed_client
    client.post("/api/prayers/set", json={"prayers": {"fajr": 10}})
    service = PrayerService()
    await asyncio.gather(
        service.update_prayer_count(telegram_id, "fajr", 1),
        service.update_prayer_count(telegram_id, "fajr", 1),
        service.increase_missed_prayers(telegram_id, "fajr", 3),
    )
    prayer = client.get("/api/prayers").json()[0]
    assert (prayer["completed"], prayer["total_missed"]) == (2, 13)
    history = client.get("/api/prayers/history").json()
    assert {(row["previous_value"], row["new_value"]) for row in history if row["action"] == "add"} == {(0, 1), (1, 2)}

    assert client.patch("/api/prayers/fajr", json={"change": -5}).status_code == 200
    assert client.get("/api/prayers").json()[0]["completed"] == 0


async def test_increase_missed_prayers(authed_client):
    client, _ = authed_client
    client.post("/api/prayers/set", json={"prayers": {"asr": 10}})

    response = client.post("/api/prayers/asr/missed", json={"amount": 3})

    assert response.status_code == 200
    prayers = {p["prayer_type"]: p for p in client.get("/api/prayers").json()}
    assert prayers["asr"]["total_missed"] == 13


async def test_reset_prayers_clears_counts(authed_client):
    client, _ = authed_client
    client.post("/api/prayers/set", json={"prayers": {"isha": 20}})

    response = client.delete("/api/prayers")

    assert response.status_code == 200
    assert client.get("/api/prayers").json() == []


async def test_prayer_history_records_actions(authed_client):
    client, _ = authed_client
    client.post("/api/prayers/set", json={"prayers": {"witr": 7}})
    client.patch("/api/prayers/witr", json={"change": 2})

    response = client.get("/api/prayers/history")

    assert response.status_code == 200
    actions = [h["action"] for h in response.json()]
    assert "set" in actions
    assert "add" in actions


async def test_prayers_require_authentication(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.get("/api/prayers")

    assert response.status_code == 401
