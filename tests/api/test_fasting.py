import asyncio

from httpx import ASGITransport, AsyncClient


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


async def test_concurrent_fasting_updates_do_not_lose_days(authed_client):
    client, _ = authed_client
    async with AsyncClient(
        transport=ASGITransport(app=client.app), base_url="https://testserver", cookies=client.cookies,
    ) as asynchronous_client:
        responses = await asyncio.gather(*(
            asynchronous_client.post("/api/fasting/missed", json={"change": 3})
            for _ in range(6)
        ))

    assert all(response.status_code == 200 for response in responses)
    assert client.get("/api/fasting").json()["fasting_missed_days"] == 18


async def test_history_is_private_and_paged_in_write_order(authed_client, monkeypatch):
    from .conftest import login, make_client

    client, user_id = authed_client
    other = make_client(monkeypatch)
    path = "/api/fasting/history"
    assert other.get(path).status_code == 401
    await login(other, user_id + 1)
    assert client.get(path).json() == []
    client.post("/api/fasting/missed", json={"change": 3})
    other.post("/api/fasting/missed", json={"change": 9})
    client.patch("/api/fasting", json={"change": 2})
    client.patch("/api/fasting", json={"change": -1})
    newest, middle = client.get(path, params={"limit": 2}).json()
    assert newest["source"] == "web"
    assert newest["created_at"].endswith("Z") and "user_id" not in newest
    assert (newest["completed_before"], newest["completed_after"]) == (2, 1)
    assert (middle["completed_before"], middle["completed_after"]) == (0, 2)
    assert (middle["missed_before"], middle["missed_after"]) == (3, 3)
    client.post("/api/fasting/missed", json={"change": 1})
    first, = client.get(path, params={"before_id": middle["id"]}).json()
    assert (first["action"], first["missed_before"], first["missed_after"]) == ("missed", 0, 3)
    assert [event["missed_after"] for event in other.get(path).json()] == [9]
    for params in ({"limit": 0}, {"limit": 101}, {"before_id": -1}, {"before_id": 2**64}):
        assert client.get(path, params=params).status_code == 422


async def test_no_phantom_events_when_no_days_left_or_no_change(authed_client):
    client, _ = authed_client
    assert client.patch("/api/fasting", json={"change": 1}).status_code == 409
    assert client.patch("/api/fasting", json={"change": -2}).is_success
    assert client.post("/api/fasting/missed", json={"change": 0}).is_success
    assert client.get("/api/fasting/history").json() == []
    client.post("/api/fasting/missed", json={"change": 1})
    assert client.patch("/api/fasting", json={"change": 2}).status_code == 409
    assert client.patch("/api/fasting", json={"change": 1}).is_success
    assert client.post("/api/fasting/missed", json={"change": -1}).status_code == 409
    assert len(client.get("/api/fasting/history").json()) == 2


async def test_bot_and_site_can_only_mark_last_day_once(authed_client):
    from app.core.database.repositories.fasting_repository import FastingConflict, FastingRepository

    client, user_id = authed_client
    client.post("/api/fasting/missed", json={"change": 1})
    async with AsyncClient(
        transport=ASGITransport(app=client.app), base_url="https://testserver", cookies=client.cookies,
    ) as site:
        bot_result, web_result = await asyncio.gather(
            FastingRepository().apply(user_id, "completed", 1, source="bot"),
            site.patch("/api/fasting", json={"change": 1}), return_exceptions=True,
        )
    last, first = client.get("/api/fasting/history").json()
    if isinstance(bot_result, FastingConflict):
        assert web_result.status_code == 200 and last["source"] == "web"
    else:
        assert bot_result.changed and web_result.status_code == 409 and last["source"] == "bot"
    assert (first["completed_after"], last["completed_before"], last["completed_after"]) == (0, 0, 1)
    assert client.get("/api/fasting").json()["fasting_remaining_days"] == 0


async def test_replace_fasting_total_keeps_progress_until_explicit_reset(authed_client):
    client, _ = authed_client
    client.post("/api/fasting/missed", json={"change": 100})
    client.patch("/api/fasting", json={"change": 20})
    payload = {"missed": 30, "expected_missed": 100, "expected_completed": 20}
    assert client.put("/api/fasting", json=payload).json()["fasting_remaining_days"] == 10
    payload["reset_completed"] = True
    assert client.put("/api/fasting", json=payload).status_code == 409
    payload["expected_missed"] = 30
    assert client.put("/api/fasting", json=payload).json()["fasting_remaining_days"] == 30
    events = client.get("/api/statistics/export").json()["fasting_history"]
    assert [(e["missed_after"], e["completed_after"]) for e in events] == [(30, 0), (30, 20), (100, 20), (100, 0)]
    assert events[0]["action"] == "calculation" and events[0]["source"] == "web"
