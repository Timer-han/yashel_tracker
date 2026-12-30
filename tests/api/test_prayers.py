import asyncio
from datetime import datetime, timezone
from sqlite3 import OperationalError

import pytest

from app.core.database.repositories.prayer_history_repository import PrayerHistoryRepository
from app.core.database.connection import db_manager
from app.core.services.prayer_service import PrayerService
from app.core.services.user_service import UserService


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
    assert response.json()["counts"]["fajr"] == 300


async def test_negative_prayer_debts_are_rejected(authed_client):
    client, _ = authed_client

    assert client.post("/api/prayers/set", json={"prayers": {"fajr": -1}, "expected_totals": {"fajr": 0}}).status_code == 422
    assert client.post("/api/prayers/fajr/missed", json={"amount": -1}).status_code == 422
    assert client.get("/api/prayers").json() == []


@pytest.mark.parametrize(("calculator", "options"), [
    ("male-simple", {}),
    ("male-with-breaks", {"break_days": 20}),
    ("female-complex", {"hayd_data": {"average_hayd": 5}}),
])
async def test_calculator_rejects_reverse_dates(calculator, options, temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.post(f"/api/prayers/calculate/{calculator}", json={
        "maturity_date": "2020-01-11", "prayer_start_date": "2020-01-01", **options,
    })

    assert response.status_code == 422


async def test_legacy_calculator_save_preserves_completed_and_safar(authed_client):
    client, _ = authed_client
    assert client.post("/api/prayers/set", json={"prayers": {"fajr": 10, "zuhr_safar": 7}, "expected_totals": {"fajr": 0, "zuhr_safar": 0}}).status_code == 200
    assert client.patch("/api/prayers/fajr", json={"change": 3}).status_code == 200
    assert client.patch("/api/prayers/zuhr_safar", json={"change": 2}).status_code == 200
    counts = client.post("/api/prayers/calculate/male-simple", json={
        "maturity_date": "2020-01-01", "prayer_start_date": "2020-01-21",
    }).json()["counts"]

    expected = {**dict.fromkeys(counts, 0), "fajr": 10, "zuhr_safar": 7}
    assert client.post("/api/prayers/set", json={"prayers": counts, "expected_totals": expected}).status_code == 200
    by_type = {p["prayer_type"]: p for p in client.get("/api/prayers").json()}
    assert (by_type["fajr"]["total_missed"], by_type["fajr"]["completed"], by_type["fajr"]["remaining"]) == (20, 3, 17)
    assert (by_type["zuhr_safar"]["total_missed"], by_type["zuhr_safar"]["completed"]) == (7, 2)
    assert "asr_safar" not in by_type
    assert any(
        row["prayer_type"] == "fajr" and row["previous_value"] == 10 and row["new_value"] == 20
        for row in client.get("/api/prayers/history").json()
    )

    assert client.put("/api/prayers", json={"prayers": {"zuhr_safar": 0}, "expected_totals": {"zuhr_safar": 7}}).status_code == 200
    safar = next(p for p in client.get("/api/prayers").json() if p["prayer_type"] == "zuhr_safar")
    assert (safar["total_missed"], safar["completed"], safar["remaining"]) == (0, 2, 0)


async def test_recalculation_detects_a_stale_preview_but_keeps_concurrent_completion(authed_client):
    client, telegram_id = authed_client
    client.post("/api/prayers/set", json={"prayers": {"fajr": 10}, "expected_totals": {"fajr": 0}})
    client.post("/api/prayers/fajr/missed", json={"amount": 1})
    response = client.post("/api/prayers/set", json={"prayers": {"fajr": 20}, "expected_totals": {"fajr": 10}})

    assert response.status_code == 409
    assert client.get("/api/prayers").json()[0]["total_missed"] == 11

    service = PrayerService()
    await asyncio.gather(
        service.set_user_prayers(telegram_id, {"fajr": 20}, expected_totals={"fajr": 11}),
        service.update_prayer_count(telegram_id, "fajr", 1),
    )
    prayer = client.get("/api/prayers").json()[0]
    assert (prayer["total_missed"], prayer["completed"], prayer["remaining"]) == (20, 1, 19)


async def test_recalculation_rolls_back_totals_and_history_together(authed_client, monkeypatch):
    client, telegram_id = authed_client
    client.post("/api/prayers/set", json={"prayers": {"fajr": 10, "zuhr": 9}, "expected_totals": {"fajr": 0, "zuhr": 0}})
    old_prayers = client.get("/api/prayers").json()
    old_history = client.get("/api/prayers/history").json()
    insert_history_record = PrayerHistoryRepository.insert_history_record

    async def fail_on_second_record(connection, record):
        if record.prayer_type == "zuhr":
            raise OperationalError("simulated history write error")
        await insert_history_record(connection, record)

    monkeypatch.setattr(PrayerHistoryRepository, "insert_history_record", staticmethod(fail_on_second_record))

    with pytest.raises(OperationalError, match="simulated history write error"):
        await PrayerService().set_user_prayers(telegram_id, {"fajr": 20, "zuhr": 15})

    assert client.get("/api/prayers").json() == old_prayers
    assert client.get("/api/prayers/history").json() == old_history


async def test_set_then_get_prayers_round_trips(authed_client):
    client, _ = authed_client

    set_response = client.post("/api/prayers/set", json={"prayers": {"fajr": 100, "zuhr": 100}, "expected_totals": {"fajr": 0, "zuhr": 0}})
    assert set_response.status_code == 200

    get_response = client.get("/api/prayers")
    assert get_response.status_code == 200
    by_type = {p["prayer_type"]: p for p in get_response.json()}
    assert by_type["fajr"]["total_missed"] == 100
    assert by_type["fajr"]["remaining"] == 100


async def test_set_prayers_rejects_unknown_prayer_type(authed_client):
    client, _ = authed_client

    response = client.post("/api/prayers/set", json={"prayers": {"not_a_real_prayer": 10}, "expected_totals": {"not_a_real_prayer": 0}})

    assert response.status_code == 400


async def test_patch_prayer_count_increments_completed(authed_client):
    client, _ = authed_client
    client.post("/api/prayers/set", json={"prayers": {"fajr": 50}, "expected_totals": {"fajr": 0}})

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
    client.post("/api/prayers/set", json={"prayers": {"fajr": 10}, "expected_totals": {"fajr": 0}})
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
    client.post("/api/prayers/set", json={"prayers": {"asr": 10}, "expected_totals": {"asr": 0}})

    response = client.post("/api/prayers/asr/missed", json={"amount": 3})

    assert response.status_code == 200
    prayers = {p["prayer_type"]: p for p in client.get("/api/prayers").json()}
    assert prayers["asr"]["total_missed"] == 13


async def test_reset_prayers_clears_counts(authed_client):
    client, _ = authed_client
    client.post("/api/prayers/set", json={"prayers": {"isha": 20}, "expected_totals": {"isha": 0}})

    assert client.delete("/api/prayers").status_code == 422
    response = client.request("DELETE", "/api/prayers", json={"expected_counts": {"isha": [20, 0]}})

    assert response.status_code == 200
    assert client.get("/api/prayers").json() == []
    assert client.get("/api/prayers/history").json()[0]["action"] == "reset"


async def test_reset_refuses_stale_snapshot_and_rolls_back_on_history_error(authed_client, monkeypatch):
    client, _ = authed_client
    client.put("/api/prayers", json={"prayers": {"fajr": 2}, "expected_totals": {"fajr": 0}})
    client.patch("/api/prayers/fajr", json={"change": 1})
    client.post("/api/prayers/isha_safar/missed", json={"amount": 1})
    original = client.get("/api/prayers").json()
    history = client.get("/api/prayers/history").json()

    def reset(counts):
        return client.request("DELETE", "/api/prayers", json={"expected_counts": counts})

    assert reset({"fajr": [2, 1]}).status_code == 409
    assert reset({"fajr": [2, 0], "isha_safar": [1, 0]}).status_code == 409

    async def fail_insert(connection, record):
        raise OperationalError("reset history error")

    monkeypatch.setattr(PrayerHistoryRepository, "insert_history_record", staticmethod(fail_insert))
    with pytest.raises(OperationalError, match="reset history error"):
        reset({"fajr": [2, 1], "isha_safar": [1, 0]})
    assert client.get("/api/prayers").json() == original
    assert client.get("/api/prayers/history").json() == history


async def test_surplus_completion_does_not_offset_other_debts(authed_client):
    client, _ = authed_client
    client.put("/api/prayers", json={"prayers": {"fajr": 10, "isha": 4}, "expected_totals": {"fajr": 0, "isha": 0}})
    client.patch("/api/prayers/fajr", json={"change": 10})
    client.put("/api/prayers", json={"prayers": {"fajr": 1}, "expected_totals": {"fajr": 10}})
    stats = client.get("/api/statistics/me").json()
    assert (stats["total_missed"], stats["total_completed"], stats["total_remaining"]) == (5, 10, 4)
    totals = await PrayerService().prayer_repo.get_statistics()
    assert {p["prayer_type"]: p["total_remaining"] for p in totals["prayer_statistics"]} == {"fajr": 0, "isha": 4}


async def test_prayer_history_records_actions(authed_client):
    client, _ = authed_client
    client.post("/api/prayers/set", json={"prayers": {"witr": 7}, "expected_totals": {"witr": 0}})
    client.patch("/api/prayers/witr", json={"change": 2})

    response = client.get("/api/prayers/history")

    assert response.status_code == 200
    actions = [h["action"] for h in response.json()]
    assert "set" in actions
    assert "add" in actions


async def test_history_pages_keep_stored_dates_and_are_private_during_new_marks(authed_client):
    client, user_id = authed_client
    other_id = user_id + 1
    await UserService().get_or_create_user(telegram_id=other_id)
    service = PrayerService()
    await service.set_user_prayers(user_id, {"fajr": 20})
    first = await service.update_prayer_count(user_id, "fajr", 1)
    other = await service.increase_missed_prayers(other_id, "isha")
    second = await service.update_prayer_count(user_id, "fajr", 5)
    connection = await db_manager.get_connection()
    try:
        await connection.execute("UPDATE prayer_history SET created_at = '2025-12-31 22:30:00'")
        await connection.commit()
    finally:
        await connection.close()

    latest, = client.get("/api/prayers/history?limit=1").json()
    assert latest["id"] == second and latest["new_value"] == 6
    assert datetime.fromisoformat(latest["created_at"]) == datetime(2025, 12, 31, 22, 30, tzinfo=timezone.utc)
    await service.increase_missed_prayers(user_id, "asr")
    older = client.get(f"/api/prayers/history?before_id={second}").json()
    assert [row["action"] for row in older] == ["add", "set"]
    assert older[0]["id"] == first
    assert client.get(f"/api/prayers/history?before_id={other}").json() == []
    assert client.get("/api/prayers/history?limit=-1").status_code == 422
    assert client.get("/api/prayers/history?before_id=0").status_code == 422
    assert client.get("/api/prayers/history").json()[0]["action"] == "add_missed"


async def test_prayers_require_authentication(temp_db, monkeypatch):
    from .conftest import make_client
    client = make_client(monkeypatch)

    response = client.get("/api/prayers")

    assert response.status_code == 401
    assert client.get("/api/prayers/history").status_code == 401


@pytest.mark.parametrize(("after", "expected"), [
    ({"cycle_resume_date": "2017-09-30"}, 922),
    ({"cycle_resume_date": "2017-05-30", "hayd_after": 3, "cycle_length_after": 28}, 909),
])
async def test_extended_period_distinguishes_absent_and_resumed_cycle(authed_client, after, expected):
    client, _ = authed_client
    response = client.post("/api/prayers/calculate/female-complex", json={
        "maturity_date": "2015-01-01", "prayer_start_date": "2017-09-30",
        "hayd_data": {"average_hayd": 5, "cycle_length": 28},
        "births_data": [{"conception_date": "2015-10-08", "date": "2016-07-14",
                         "nifas_days": 40, **after}],
    })
    assert response.status_code == 200
    assert response.json()["counts"]["fajr"] == expected


@pytest.mark.parametrize(("method", "path"), [("post", "/api/prayers/set"), ("put", "/api/prayers")])
async def test_reset_is_explicit_scoped_and_requires_current_preview(authed_client, method, path):
    client, _ = authed_client
    client.post("/api/prayers/set", json={"prayers": {"fajr": 10, "zuhr": 8, "zuhr_safar": 7}, "expected_totals": {"fajr": 0, "zuhr": 0, "zuhr_safar": 0}})
    for prayer_type in ("fajr", "zuhr_safar"):
        client.patch(f"/api/prayers/{prayer_type}", json={"change": 3})
    save = getattr(client, method)
    payload = {"prayers": {"zuhr": 15, "fajr": 10}, "reset_completed_from": {"fajr": 3, "zuhr": 0}}
    assert save(path, json=payload).status_code == 422
    payload["expected_totals"] = {"fajr": 10, "zuhr": 8}
    assert save(path, json={**payload, "reset_completed_from": {"fajr": 3}}).status_code == 422
    client.patch("/api/prayers/fajr", json={"change": 1})
    old_history = client.get("/api/prayers/history").json()
    assert save(path, json=payload).status_code == 409
    assert client.get("/api/prayers/history").json() == old_history
    payload["reset_completed_from"]["fajr"] = 4
    assert save(path, json=payload).status_code == 200
    by_type = {p["prayer_type"]: p for p in client.get("/api/prayers").json()}
    assert by_type["fajr"]["completed"] == 0 and by_type["fajr"]["remaining"] == 10
    assert by_type["zuhr"]["total_missed"] == 15
    assert by_type["zuhr_safar"]["completed"] == 3
    history = client.get("/api/prayers/history").json()
    assert all(entry in history for entry in old_history)
    assert any(h["action"] == "reset_completed" and h["previous_value"] == 4 and h["new_value"] == 0 for h in history)


async def test_undo_only_reverts_the_specific_current_mark_once(authed_client):
    client, user_id = authed_client
    assert client.patch("/api/prayers/fajr", json={"change": 1}).status_code == 409
    assert client.get("/api/prayers").json() == []
    mark = client.post("/api/prayers/fajr/missed", json={"amount": 1}).json()["mark_id"]
    done = client.patch("/api/prayers/fajr", json={"change": 1}).json()["mark_id"]
    assert client.patch("/api/prayers/fajr", json={"change": 1}).status_code == 409
    assert not await PrayerService().undo_mark(user_id + 1, "fajr", done)
    assert client.post(f"/api/prayers/fajr/undo/{mark}").status_code == 409
    assert client.post(f"/api/prayers/zuhr/undo/{done}").status_code == 409
    assert client.post(f"/api/prayers/fajr/undo/{done}").status_code == 200
    assert client.post(f"/api/prayers/fajr/undo/{done}").status_code == 409
    assert client.get("/api/prayers").json()[0]["remaining"] == 1

    client.patch("/api/prayers/fajr", json={"change": 1})
    missed = client.post("/api/prayers/fajr/missed", json={"amount": 1}).json()["mark_id"]
    assert client.get("/api/prayers").json()[0]["completed"] == 1
    assert client.post(f"/api/prayers/fajr/undo/{missed}").status_code == 200
    assert client.get("/api/prayers").json() == [
        {"prayer_type": "fajr", "total_missed": 1, "completed": 1, "remaining": 0}
    ]


async def test_large_counts_are_rejected_without_replacing_or_rounding_progress(authed_client):
    client, _ = authed_client
    limit = 2**53 - 1
    assert client.put("/api/prayers", json={"prayers": {"fajr": limit}, "expected_totals": {"fajr": 0}}).status_code == 200
    assert client.put("/api/prayers", json={"prayers": {"fajr": 10**30}, "expected_totals": {"fajr": limit}}).status_code == 422
    assert client.post("/api/prayers/fajr/missed", json={"amount": 1}).status_code == 409
    assert client.get("/api/prayers").json()[0]["total_missed"] == limit


async def test_b05_reserve_cannot_be_disabled_and_preview_does_not_write(authed_client):
    client, _ = authed_client
    url = "/api/prayers/calculate/female-complex"
    data = {
        "maturity_date": "2020-01-01", "prayer_start_date": "2020-04-10",
        "hayd_data": {"use_total": True, "total_hayd_days": 0}, "on_time": {"fajr": 1},
    }
    result = client.post(url, json=data).json()
    assert result["counts"]["fajr"] == 99 and result["counts"]["witr"] == 101
    assert result["reserve"]["fajr"] == 0 and result["reserve"]["witr"] == 1
    assert client.post(url, json={**data, "reserve": False}).status_code == 422
    error = client.post(url, json={**data, "on_time": {"fajr": 101}})
    assert error.status_code == 422 and error.json()["detail"] == "on_time"
    simple = client.post("/api/prayers/calculate/missed-days", json={"days": 100})
    assert simple.json()["counts"]["fajr"] == 100
    assert client.get("/api/prayers").json() == []


async def test_female_calculator_rejects_future_dates_and_boolean_counts(authed_client):
    from datetime import date, timedelta

    client, _ = authed_client
    url = "/api/prayers/calculate/female-complex"
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    data = {
        "maturity_date": "2020-01-01", "prayer_start_date": "2021-01-01",
        "hayd_data": {"use_total": True, "total_hayd_days": 0},
    }
    for key in ("prayer_start_date", "menopause_date"):
        response = client.post(url, json={**data, key: tomorrow})
        assert response.status_code == 422 and response.json()["detail"] == "future_date"
    assert client.post(url, json={**data, "on_time": {"fajr": True}}).status_code == 422
    assert client.post("/api/prayers/calculate/missed-days", json={"days": False}).status_code == 422


async def test_irregular_cycle_records_through_the_api(authed_client):
    client, _ = authed_client
    response = client.post("/api/prayers/calculate/female-complex", json={
        "maturity_date": "2015-01-01", "prayer_start_date": "2017-05-30",
        "regular_cycle": False, "hayd_data": {"sample": {"cycles": 4, "hayd_days": 20, "days": 112}},
        "miscarriages_data": [{"conception_date": "2015-10-08", "date": "2016-07-14",
                                "nifas_days": 40, "hayd_after": 3, "cycle_length_after": 28}],
    })
    assert response.status_code == 200
    result = response.json()
    assert (result["hayd_days"], result["eligible_days"], result["counts"]["witr"]) == (80, 560, 767)


@pytest.mark.parametrize(("method", "path"), [("post", "/api/prayers/set"), ("put", "/api/prayers")])
async def test_save_requires_snapshot_and_strict_nonempty_counts(authed_client, method, path):
    client, _ = authed_client
    save = getattr(client, method)
    before = {"fajr": 0}
    assert save(path, json={"prayers": {"fajr": 12}, "expected_totals": before}).status_code == 200
    history = client.get("/api/prayers/history").json()
    for payload in [
        {"prayers": {"fajr": 42}},
        {"prayers": {"fajr": 42}, "expected_totals": None},
        {"prayers": {}, "expected_totals": {}},
        {"prayers": {"fajr": True}, "expected_totals": {"fajr": 12}},
        {"prayers": {"fajr": 1.5}, "expected_totals": {"fajr": 12}},
        {"prayers": {"fajr": 0}, "expected_totals": {"fajr": False}},
    ]:
        assert save(path, json=payload).status_code == 422
    assert save(path, json={"prayers": {"fajr": 0}, "expected_totals": before}).status_code == 409
    assert client.get("/api/prayers").json()[0]["total_missed"] == 12
    assert client.get("/api/prayers/history").json() == history


async def test_api_cycle_bounds_hidden_fields_and_conflicting_event_types(authed_client):
    client, _ = authed_client
    url = "/api/prayers/calculate/female-complex"
    event = {"conception_date": "2020-01-01", "date": "2020-10-07", "nifas_days": 40}
    payload = {
        "maturity_date": "2020-01-01", "prayer_start_date": "2021-01-01",
        "hayd_data": {"average_hayd": 5, "cycle_length": 28}, "births_data": [event],
    }
    for changes, code in [
        ({"miscarriages_data": [event]}, "overlap"),
        ({"births_data": [{**event, "cycle_resume_date": "2021-01-02"}]}, "resume"),
        ({"births_data": [{**event, "conception_date": "2021-01-01", "date": "2021-09-01"}]}, "conception_range"),
    ]:
        response = client.post(url, json={**payload, **changes})
        assert response.status_code == 422 and response.json()["detail"] == code
    payload["hayd_data"] = {"use_total": True, "total_hayd_days": 10}
    expected = client.post(url, json=payload)
    assert expected.status_code == 200
    event.update(cycle_resume_date="2099-12-30", hayd_after=0, cycle_length_after=0)
    assert client.post(url, json=payload).json() == expected.json()
