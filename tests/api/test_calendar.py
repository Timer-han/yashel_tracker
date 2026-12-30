from datetime import date, timedelta
import sqlite3

import pytest

from .conftest import login, make_client

from app.core.database.repositories.calendar_repository import series


def calendar_today():
    return date(2026, 12, 30)


@pytest.fixture(autouse=True)
def stable_day(monkeypatch):
    for module in ("calendar_repository", "fasting_repository"):
        monkeypatch.setattr(f"app.core.database.repositories.{module}.calendar_today", calendar_today)

URL = "/api/statistics/calendar"
DAY = timedelta(days=1)


def snapshot(client):
    return client.get(URL).json()["fasting"]


def edit(client, action, day=None, state=None, code=200, include=None):
    state = state or snapshot(client)
    response = client.put(URL, json=dict(action=action, include=include, day=day and day.isoformat(), revision=state["revision"]))
    assert response.status_code == code, response.text
    return response.json()


async def test_daily_totals_and_midnight_undo(authed_client, temp_db):
    client, uid = authed_client
    client.post("/api/prayers/set", json={"prayers": {"fajr": 50}, "expected_totals": {"fajr": 0}})
    client.patch("/api/prayers/fajr", json={"change": 12})
    with sqlite3.connect(temp_db) as db:
        db.execute("UPDATE prayer_history SET created_at='2024-12-31 22:30:00' WHERE user_id=?", (uid,))
        mark = db.execute("SELECT max(id) FROM prayer_history").fetchone()[0]
    assert client.get(URL).json()["prayers"] == {"2025-01-01": 12}
    assert client.post(f"/api/prayers/fajr/undo/{mark}").status_code == 200
    assert client.get(URL).json()["prayers"] == {}


async def test_days_counter_privacy_and_stale_edits(authed_client, monkeypatch):
    client, _ = authed_client
    today = calendar_today()
    other = make_client(monkeypatch)
    assert other.get(URL).status_code == 401
    await login(other, 12345)
    edit(client, "regular", today, code=409, include=True)
    client.post("/api/fasting/missed", json={"change": 7})
    edit(client, "regular", today + DAY, code=409)
    old = snapshot(client)
    result = edit(client, "regular", today, old)
    assert result["totals"]["fasting_remaining_days"] == 6
    edit(client, "regular", today, old, 409)
    assert snapshot(other)["days"] == {}
    assert edit(client, "clear", today)["totals"]["fasting_completed_days"] == 0
    assert [h["completed_after"] for h in client.get("/api/fasting/history").json()] == [0, 1, 0]
    client.patch("/api/fasting", json={"change": 3})
    result = edit(client, "regular", today - DAY)
    assert result["days"][(today - DAY).isoformat()] == "recorded" and result["totals"]["fasting_completed_days"] == 3
    client.patch("/api/fasting", json={"change": 1})
    assert snapshot(client)["days"][today.isoformat()] == "regular"
    client.put("/api/fasting", json=dict(missed=5, reset_completed=True, expected_missed=7, expected_completed=4))
    assert snapshot(client)["days"] == {(today - DAY).isoformat(): "recorded"}


async def test_kaffarat_full_run_break_repair_and_cancel(authed_client):
    client, _ = authed_client
    today = calendar_today()
    start = today - 59 * DAY
    state = edit(client, "start", start)
    edit(client, "kaffarat", start - DAY, code=409)
    state = snapshot(client)
    edit(client, "kaffarat", today + DAY, code=409)
    for i in range(60):
        state = edit(client, "kaffarat", start + i * DAY, state)
    assert state["plan"]["streak"] == 60
    assert state["totals"]["fasting_completed_days"] == 0
    assert client.get("/api/statistics/export").json()["fasting_calendar"]["days"] == state["days"]
    assert edit(client, "skip", today - 3 * DAY)["plan"]["streak"] == 0
    assert edit(client, "kaffarat", today - 3 * DAY)["plan"]["streak"] == 60
    assert edit(client, "clear", today)["plan"]["streak"] == 59
    assert edit(client, "skip", today)["plan"]["first"] == start.isoformat()
    edit(client, "regular", start, code=409, include=True)
    edit(client,"cancel",code=409)
    assert manage(client, "cancel", state["kaffarats"][0]["id"])["days"] == {}


def test_leap_year_and_missing_day():
    start = date(2024, 1, 1)
    days = {start.isoformat(): "kaffarat"}
    assert series(start.isoformat(), days, start)["end"] == date(2024, 2, 29)
    assert series(start.isoformat(), days, start + DAY)["streak"] == 1
    assert series(start.isoformat(), days, start + 2 * DAY)["streak"] == 0


async def test_full_profile_reset_clears_plan_and_dates(authed_client):
    from app.core.database.repositories.user_repository import UserRepository

    client, uid = authed_client
    today = calendar_today()
    edit(client, "start", today - 59*DAY)
    edit(client, "kaffarat", today)
    client.post("/api/fasting/missed", json={"change": 3})
    edit(client, "regular", today - 60*DAY)
    await UserRepository().update_user(uid, reset_fasting=True, is_registered=False)
    assert snapshot(client)["days"] == {}
    assert snapshot(client)["plan"] is None


def batch(client, action, dates, status=200):
    response = client.put(URL, json=dict(action="missed" if action=="counted" else action, include=action=="counted", dates=dates, revision=snapshot(client)["revision"]))
    assert response.status_code == status, response.text
    return response.json()


async def test_ramadan_batch_one_decision_no_double_count(authed_client):
    client, _ = authed_client
    days = ["2026-02-19", "2026-02-28", "2026-03-19"]
    batch(client, "missed", days[:1])
    state = batch(client, "counted", days)
    assert state["totals"]["fasting_missed_days"] == 2
    assert state["days"][days[0]] == "missed"
    assert batch(client, "counted", days) == state
    assert len(client.get("/api/fasting/history").json()) == 1
    state = batch(client, "observed", days[1:])
    assert state["totals"]["fasting_missed_days"] == state["totals"]["fasting_completed_days"] == 0
    assert batch(client, "clear", days)["days"] == {}


async def test_invalid_ramadan_batch_is_atomic(authed_client):
    client, _ = authed_client
    day = "2026-02-19"
    for other in ("0999-02-18", "2026-02-18", day, "2027-02-12"):
        batch(client, "counted", [day, other], 409)
    assert snapshot(client)["days"] == {}
    client.post("/api/fasting/missed", json={"change": 2})
    edit(client, "regular", date.fromisoformat(day),code=409)
    batch(client, "counted", [day])
    client.put("/api/fasting", json=dict(missed=5, reset_completed=False, expected_missed=3, expected_completed=0))
    assert batch(client, "clear", [day])["totals"]["fasting_missed_days"] == 5


async def test_allowed_status_and_counter_replacement(authed_client):
    client, _ = authed_client
    day = date(2026, 3, 1)
    first = edit(client, "missed", day)
    assert first["totals"]["fasting_missed_days"] == 1
    assert edit(client, "missed", day - DAY)["totals"] == first["totals"]
    assert edit(client, "missed", day, include=False)["totals"]["fasting_missed_days"] == 0
    client.post("/api/fasting/missed", json={"change": 5})
    edit(client,"observed",day)
    for status in ("kaffarat", "skip", "regular"):
        edit(client, status, day, code=409)
    day = date(2026,12,1)
    for status in ("observed", "missed", "kaffarat", "skip"):
        edit(client, status, day, code=409)
    assert snapshot(client)["kaffarats"] == []
    state = edit(client, "regular", day, include=True)
    assert state["totals"]["fasting_completed_days"] == 1
    assert edit(client, "regular", day, include=True) == state
    edit(client, "start", day - DAY, code=409)
    assert snapshot(client) == state

async def test_cannot_cancel_already_repaid_debt(authed_client):
    client, _ = authed_client
    day = date(2026, 3, 19)
    edit(client, "missed", day, include=True)
    saved = edit(client, "regular", day + DAY, include=True)
    edit(client, "observed", day, code=409)
    assert snapshot(client) == saved


def manage(client, action, kid=None, status=200, **values):
    response = client.put(URL, json=dict(action=action, kaffarat_id=kid,
                                         revision=snapshot(client)["revision"], **values))
    assert response.status_code == status, response.text
    return response.json()


async def test_multiple_plans_privacy_archive_and_delete(authed_client, monkeypatch):
    client, _ = authed_client
    other = make_client(monkeypatch)
    await login(other, 2255)
    plans = manage(client, "create", quantity=3)["kaffarats"]
    assert len(plans) == 3 and all(not p["attempts"] for p in plans)
    one, two, three = [p["id"] for p in plans]
    manage(other, "start", one, 409, day="2026-12-01")
    manage(client, "kaffarat", None, 409, day="2026-12-29")
    manage(client, "kaffarat", one, 409, day="2026-08-01")
    manage(client, "start", one, day="2026-08-01")
    manage(client, "start", two, day="2026-11-24")
    manage(client, "kaffarat", one, day="2026-08-01")
    s = manage(client, "kaffarat", two, day="2026-12-30")
    assert s["owners"] == {"2026-08-01":one, "2026-12-30":two}
    assert [p["progress"]["streak"] for p in s["kaffarats"][:2]] == [0,1]
    manage(client, "kaffarat", two, 409, dates=["2026-12-28","2026-08-01"])
    assert snapshot(client) == s
    manage(client, "archive", one)
    manage(client, "clear", None, 409, day="2026-08-01")
    assert manage(client, "restore", one) == s
    result = manage(client, "cancel", one)
    assert result["owners"] == {"2026-12-30":two}
    assert [k["id"] for k in result["kaffarats"]] == [two,three]
    assert result["days"] == {"2026-12-30":"kaffarat"}


async def test_multiple_attempts_and_independent_completion(authed_client):
    client, _ = authed_client
    kid = manage(client, "create", title="First")["kaffarats"][0]["id"]
    manage(client, "start", kid, day="2026-04-01")
    manage(client, "kaffarat", kid, dates=["2026-04-01","2026-04-02"])
    manage(client, "skip", kid, day="2026-04-03")
    manage(client, "restart", kid, 409, day="2026-04-03")
    manage(client, "restart", kid, day="2026-05-01")
    s = manage(client, "start", kid, day="2026-05-02")
    assert [a["start"] for a in s["kaffarats"][0]["attempts"]] == ["2026-04-01","2026-05-02"]
    days = [(date(2026,5,2)+n*DAY).isoformat() for n in range(60)]
    s = manage(client, "kaffarat", kid, dates=days)
    assert s["kaffarats"][0]["attempts"][0]["runs"][0]["length"] == 2
    assert s["kaffarats"][0]["progress"]["streak"] == 60
    manage(client, "restart", kid, 409, day="2026-11-01")
    second = manage(client, "create")["kaffarats"][1]["id"]
    manage(client, "start", second, day="2026-11-01")
    s = manage(client, "kaffarat", second, day="2026-12-30")
    assert [p["progress"]["streak"] for p in s["kaffarats"]] == [60,1]
    assert s["totals"]["fasting_completed_days"] == 0
    assert client.get("/api/statistics/export").json()["fasting_calendar"]["kaffarats"] == s["kaffarats"]


async def test_fixed_window_move_intersections_and_archived_delete(authed_client):
    client, _ = authed_client
    one,two = [k["id"] for k in manage(client,"create",quantity=2)["kaffarats"]]
    for start in ("2025-12-22","2026-03-19","2026-12-30"):
        assert manage(client,"start",one,409,day=start)["detail"] == "ramadanOverlap"
    manage(client,"start",one,day="2025-12-21")
    manage(client,"start",one,day="2026-03-20")
    s = manage(client,"start",one,day="2026-11-24")
    assert len(s["slots"]) == 60
    assert min(s["slots"]) == "2026-11-24" and max(s["slots"]) == "2027-01-22"
    assert client.get("/api/statistics/fasting-calendar").json()["fasting"] == s
    for start in ("2026-09-26","2026-12-01"):
        assert manage(client,"start",two,409,day=start)["detail"] == "planOverlap"
    manage(client,"start",two,day="2026-09-25")
    for action in ("kaffarat","skip"):
        manage(client,action,one,409,day="2026-11-23")
    manage(client,"regular",None,409,day="2026-11-24")
    manage(client,"kaffarat",one,day="2026-11-24")
    manage(client,"start",one,409,day="2026-11-25")
    manage(client,"archive",one)
    assert manage(client,"cancel",one)["days"] == {}
    assert len(snapshot(client)["kaffarats"]) == 1


async def test_interruption_and_reopening_conflict(authed_client):
    client, _ = authed_client
    one,two = [k["id"] for k in manage(client,"create",quantity=2)["kaffarats"]]
    manage(client,"start",one,day="2026-09-01")
    manage(client,"skip",one,day="2026-09-10")
    manage(client,"kaffarat",one,409,day="2026-09-11")
    s = manage(client,"start",two,day="2026-09-11")
    manage(client,"clear",None,409,day="2026-09-10")
    assert snapshot(client) == s
    manage(client,"archive",two)
    manage(client,"clear",day="2026-09-10")
    manage(client,"restore",two,409)
    manage(client,"start",one,day="2026-11-24")
    client.post("/api/fasting/missed", json={"change": 2})
    assert client.patch("/api/fasting", json={"change": 1}).status_code == 200
    assert snapshot(client)["days"] == {}


async def test_old_plan_with_ramadan_is_repairable_without_losing_marks(authed_client, temp_db):
    client, uid = authed_client
    kid = manage(client,"create")["kaffarats"][0]["id"]
    manage(client,"start",kid,day="2026-11-24")
    manage(client,"kaffarat",kid,day="2026-12-30")
    with sqlite3.connect(temp_db) as db:
        db.execute("UPDATE kaffarat_attempts SET start_day='2026-12-29' WHERE kaffarat_id=?", (kid,))
    old = snapshot(client)
    assert old["plan"]["problem"] == "ramadanOverlap" and not old["slots"]
    manage(client,"regular",None,409,day="2026-12-29")
    manage(client,"skip",kid,409,day="2026-12-29")
    assert snapshot(client) == old
    fixed = manage(client,"start",kid,day="2026-11-24")
    assert fixed["days"] == old["days"] and len(fixed["slots"]) == 60
    assert fixed["plan"]["problem"] is None
