from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
import json

from ..connection import db_manager
from ...ramadan import PERIODS, is_ramadan
from .fasting_repository import FastingConflict, FastingRepository, calendar_today

DAY = timedelta(days=1)


def series(start, days, today):
    """The planned window never moves because of missing check-ins."""
    first = date.fromisoformat(start)
    end = first + 59 * DAY
    last = min(today, end)
    if last == today and today.isoformat() not in days:
        last -= DAY
    streak = 0
    while last >= first and days.get(last.isoformat()) == "kaffarat":
        streak += 1
        last -= DAY
    return dict(start=start, streak=streak, first=first, end=end)


def _problem(first, last):
    if first < "1900-01-01" or last > "2100-12-31":
        return "calendarRange"
    if any(a <= last and first <= b for a,b,_ in PERIODS):
        return "ramadanOverlap"
    return None


def _windows(plans, days, owners):
    """Clip interrupted attempts. Keep invalid preview data visible for repair."""
    slots = {}
    for plan in plans:
        attempts = plan["attempts"]
        for i, attempt in enumerate(attempts):
            first, last = attempt["start"], attempt["end"].isoformat()
            if i+1 < len(attempts):
                last = min(last, (date.fromisoformat(attempts[i+1]["start"]) - DAY).isoformat())
            if attempt["skip"]:
                last = min(last, attempt["skip"])
            attempt["until"] = last
            attempt["problem"] = _problem(first, last)
            if plan["archived"]:
                continue
            for n in range(60):
                day = (attempt["first"] + n * DAY).isoformat()
                if day > last:
                    break
                if day in slots:
                    slots[day][1]["problem"] = attempt["problem"] = "planOverlap"
                if day in days and owners.get(day) != plan["id"]:
                    attempt["problem"] = "markedOverlap"
                slots[day] = (plan["id"], attempt)
    return {d:kid for d,(kid,a) in slots.items() if not a["problem"]}


def _validate_start(state, plan, day, restart):
    end = (date.fromisoformat(day) + 59 * DAY).isoformat()
    issue = _problem(day,end)
    if issue:
        raise FastingConflict(issue)
    for other in state["kaffarats"]:
        if other["archived"]:
            continue
        for a in other["attempts"]:
            if other["id"] == plan["id"] and a == plan["attempts"][-1]:
                continue
            if a["start"] <= end and day <= a["until"]:
                raise FastingConflict("planOverlap")
    for d in state["days"]:
        if day <= d <= end and state["owners"].get(d) != plan["id"]:
            raise FastingConflict("markedOverlap")
    if not restart and plan["attempts"]:
        latest = plan["attempts"][-1]
        if any(not day <= d <= end for d in latest["marked"]):
            raise FastingConflict("outsideMarks")


async def prayer_days(user_id):
    connection = await db_manager.get_connection()
    try:
        # Apply corrections to the original day, even across New Year.
        stacks = defaultdict(list)
        counts = defaultdict(int)
        async with connection.execute("""
            SELECT prayer_type, action, amount, date(created_at, '+3 hours') AS day
            FROM prayer_history WHERE user_id = ? AND action IN
            ('add', 'undo_completed', 'remove', 'reset_completed', 'reset') ORDER BY id
        """, (user_id,)) as cursor:
            async for prayer, action, amount, day in cursor:
                if action == "reset":
                    stacks.clear()
                elif action == "reset_completed":
                    stacks.pop(prayer, None)
                elif action == "add":
                    stacks[prayer].append((day, amount))
                    counts[day] += amount
                else:
                    while stacks[prayer] and amount > 0:
                        original, size = stacks[prayer].pop()
                        counts[original] -= min(amount, size)
                        if size > amount:
                            stacks[prayer].append((original, size - amount))
                        amount -= size
        return {day: n for day, n in counts.items() if n > 0}
    finally:
        await connection.close()


def _progress(attempt, marks, today):
    start = attempt["start"]
    result = series(start,marks,today)
    end = result["end"].isoformat()
    skipped = min((d for d,k in marks.items() if k=="skip" and start <= d <= end), default=None)
    if skipped:
        result["streak"] = 0
    runs = []
    for day, kind in sorted(marks.items()):
        if not start <= day <= end or kind != "kaffarat":
            continue
        if not runs or date.fromisoformat(runs[-1]["last"]) + DAY != date.fromisoformat(day):
            runs.append(dict(first=day, length=0))
        runs[-1]["last"] = day
        runs[-1]["length"] += 1
    return {**attempt, **result, "runs": runs, "skip": skipped,
            "marked": [d for d,k in marks.items() if k != "occupied"]}


async def _snapshot(db, uid, today):
    row, = await db.execute_fetchall("""
        SELECT COALESCE(fasting_missed_days,0), COALESCE(fasting_completed_days,0)
        FROM users WHERE telegram_id = ?
    """, (uid,))
    missed, completed = row
    days, owners, marks = {}, {}, defaultdict(dict)
    for day, kind, aid, kid in await db.execute_fetchall("""
        SELECT e.day, e.kind, d.attempt_id, a.kaffarat_id
        FROM calendar_entries e LEFT JOIN kaffarat_days d ON d.entry_id=e.id
        LEFT JOIN kaffarat_attempts a ON a.id=d.attempt_id
        WHERE e.user_id=? ORDER BY e.day
    """, (uid,)):
        days[day] = kind
        if aid is not None:
            owners[day] = kid
            marks[aid][day] = kind

    plans = {}
    for kid, number, title, archived, aid, start in await db.execute_fetchall("""
        SELECT k.id,k.number,k.title,k.archived_at,a.id,a.start_day FROM kaffarats k
        LEFT JOIN kaffarat_attempts a ON a.kaffarat_id=k.id
        WHERE k.user_id=? ORDER BY k.number,a.start_day
    """, (uid,)):
        plan = plans.setdefault(kid, dict(id=kid, number=number, title=title,
                                         archived=archived is not None, attempts=[]))
        if aid is not None:
            owned = marks[aid]
            current = today.isoformat()
            if current in days and current not in owned:
                owned[current] = "occupied"
            plan["attempts"].append(_progress(dict(id=aid, start=start), owned, today))
    slots = _windows(plans.values(), days, owners)
    for plan in plans.values():
        attempts = plan["attempts"]
        plan["progress"] = next((a for a in attempts if a["streak"] == 60),
                                attempts[-1] if attempts else None)
    active = [p for p in plans.values() if not p["archived"]]
    revision = sha256(json.dumps([today, missed, completed, days, owners, plans], default=str).encode()).hexdigest()
    return dict(today=today, revision=revision, days=days, owners=owners, slots=slots, kaffarats=list(plans.values()),
                plan=active[0]["progress"] if len(active) == 1 else None,
                totals=dict(fasting_missed_days=missed, fasting_completed_days=completed,
                            fasting_remaining_days=max(0, missed - completed)))


async def _create(db, uid, quantity=1, title=None):
    row, = await db.execute_fetchall("SELECT COALESCE(MAX(number),0) FROM kaffarats WHERE user_id=?", (uid,))
    for i in range(quantity):
        cursor = await db.execute("INSERT INTO kaffarats(user_id,number,title) VALUES(?,?,?)",
                                  (uid, row[0]+i+1, (title or "").strip() or None))
    return dict(id=cursor.lastrowid, attempts=[], progress=None)


async def _target(db, uid, state, edit, auto=False):
    candidates = [p for p in state["kaffarats"] if edit.action == "cancel" or p["archived"] == (edit.action == "restore")]
    if edit.kaffarat_id is not None:
        candidates = [p for p in candidates if p["id"] == edit.kaffarat_id]
    elif not candidates and auto:
        return await _create(db, uid)
    if len(candidates) != 1:
        raise FastingConflict()
    return candidates[0]


async def _attempt(db, kid, start):
    cursor = await db.execute("INSERT INTO kaffarat_attempts(kaffarat_id,start_day) VALUES(?,?)", (kid,start))
    return dict(id=cursor.lastrowid, start=start)


async def _manage(db, uid, state, edit):
    action = edit.action
    if edit.dates or (action in ("start", "restart")) != bool(edit.day):
        raise FastingConflict()
    if action == "create":
        if edit.kaffarat_id or (edit.quantity > 1 and edit.title):
            raise FastingConflict()
        await _create(db, uid, edit.quantity, edit.title)
        return
    plan = await _target(db, uid, state, edit, auto=action == "start")
    kid, attempts = plan["id"], plan["attempts"]
    if action == "cancel":
        if edit.kaffarat_id is None:
            raise FastingConflict()
        await db.execute("""DELETE FROM calendar_entries WHERE user_id=? AND id IN (
            SELECT d.entry_id FROM kaffarat_days d JOIN kaffarat_attempts a ON a.id=d.attempt_id
            WHERE a.kaffarat_id=?)""", (uid,kid))
        await db.execute("DELETE FROM kaffarats WHERE id=? AND user_id=?", (kid,uid))
    elif action in ("archive", "restore"):
        await db.execute("""UPDATE kaffarats SET archived_at=CASE WHEN ? THEN CURRENT_TIMESTAMP END
                            WHERE id=? AND user_id=?""", (action == "archive",kid,uid))
    else:
        if not date(1900,1,1) <= edit.day <= date(2100,12,31):
            raise FastingConflict("calendarRange")
        day = edit.day.isoformat()
        _validate_start(state, plan, day, action == "restart")
        if action == "restart":
            if not attempts or day <= attempts[-1]["start"] or plan["progress"]["streak"] == 60:
                raise FastingConflict("restartDate")
            if any(d >= day and owner == kid for d, owner in state["owners"].items()):
                raise FastingConflict("restartDate")
            await _attempt(db,kid,day)
        elif not attempts:
            await _attempt(db,kid,day)
        else:
            if len(attempts) > 1 and day <= attempts[-2]["start"]:
                raise FastingConflict("restartDate")
            if await db.execute_fetchall("""
                SELECT 1 FROM kaffarat_days d JOIN calendar_entries e ON e.id=d.entry_id
                JOIN kaffarat_attempts a ON a.id=d.attempt_id
                WHERE a.kaffarat_id=? AND a.id<>? AND e.day>=? LIMIT 1
            """, (kid,attempts[-1]["id"],day)):
                raise FastingConflict()
            await db.execute("UPDATE kaffarat_attempts SET start_day=? WHERE id=?", (day,attempts[-1]["id"]))


def _kind(edit, day, state, old, bulk):
    """Preserve existing contributions when the same status is selected in bulk."""
    if edit.action == "clear":
        return None
    if edit.action not in ("regular", "missed"):
        return edit.action
    counted, recorded = ("regular", "recorded") if edit.action == "regular" else ("counted", "missed")
    if old in (counted, recorded) and (bulk or edit.include is None):
        return old
    include = edit.include
    if include is None:
        totals = state["totals"]
        include = (day == state["today"] or not any(totals.values()))
        if edit.action == "regular" and not totals["fasting_remaining_days"]:
            include = False
    return counted if include else recorded


async def _edit_dates(db, uid, state, edit, source):
    dates = edit.dates or ([edit.day] if edit.day else [])
    if not dates or (edit.dates and edit.day) or len(set(dates)) != len(dates):
        raise FastingConflict()
    if max(dates) > state["today"] or min(dates).year < 1000:
        raise FastingConflict()
    if edit.action != "clear" and min(dates).year < 1900:
        raise FastingConflict("calendarRange")
    plan = None
    if edit.action in ("kaffarat", "skip"):
        plan = await _target(db, uid, state, edit)
        if edit.action == "skip" and len(dates) != 1:
            raise FastingConflict("oneSkip")
    archived = {p["id"] for p in state["kaffarats"] if p["archived"]}
    missed = completed = 0
    for value in dates:
        day = value.isoformat()
        old = state["days"].get(day)
        owner = state["owners"].get(day)
        slot = state["slots"].get(day)
        if edit.action != "clear":
            if is_ramadan(day) != (edit.action in ("missed", "observed")):
                raise FastingConflict("ramadanOnly")
            if not slot and not is_ramadan(day) and any(
                a["problem"] and a["start"] <= day <= a["until"]
                for k in state["kaffarats"] if not k["archived"] for a in k["attempts"]
            ):
                raise FastingConflict("fixPlan")
            if plan and slot != plan["id"]:
                raise FastingConflict("planOnly")
            if (slot or owner) and not plan:
                raise FastingConflict("planOnly")
        if owner in archived or (plan and owner and owner != plan["id"]):
            raise FastingConflict()
        new = _kind(edit, value, state, old, len(dates) > 1)
        if old == new and (not plan or owner):
            continue
        if plan and plan["progress"] and plan["progress"]["streak"] == 60 and value > plan["progress"]["end"]:
            raise FastingConflict()
        if owner:
            await db.execute("""DELETE FROM kaffarat_days WHERE entry_id IN (
                SELECT id FROM calendar_entries WHERE user_id=? AND day=?)""", (uid,day))
        missed += int(new == "counted") - int(old == "counted")
        completed += int(new == "regular") - int(old == "regular")
        if new:
            await db.execute("""
                INSERT INTO calendar_entries(user_id,day,kind) VALUES (?, ?, ?)
                ON CONFLICT(user_id, day) DO UPDATE SET kind = excluded.kind
            """, (uid, day, new))
            if plan:
                attempt = next(a for a in plan["attempts"] if a["start"] <= day <= a["until"])
                await db.execute("""INSERT INTO kaffarat_days(entry_id,attempt_id)
                    SELECT id,? FROM calendar_entries WHERE user_id=? AND day=?""", (attempt["id"],uid,day))
        else:
            await db.execute("DELETE FROM calendar_entries WHERE user_id = ? AND day = ?", (uid, day))

    # Apply changes that free up balance first. Both writes share one transaction.
    adjustments = [("missed", missed), ("completed", completed)]
    if completed < 0:
        adjustments.reverse()
    for counter, delta in adjustments:
        if delta:
            await FastingRepository.apply_in_transaction(
                db, uid, counter, delta, source=source, calendar_edit=True)


async def fasting_calendar(uid, edit=None, *, source="web"):
    db = await db_manager.get_connection()
    try:
        await db.execute("PRAGMA foreign_keys=ON")
        await db.execute("BEGIN IMMEDIATE" if edit else "BEGIN")
        state = await _snapshot(db, uid, calendar_today())
        if not edit:
            return state
        if edit.revision != state["revision"]:
            raise FastingConflict()
        if edit.action in ("create", "start", "restart", "archive", "restore", "cancel"):
            await _manage(db, uid, state, edit)
        else:
            await _edit_dates(db, uid, state, edit, source)
        result = await _snapshot(db, uid, state["today"])
        # Clearing a skip or restoring an archive must not reopen an occupied window.
        problems = {a["id"]:a["problem"] for k in state["kaffarats"] if not k["archived"]
                    for a in k["attempts"] if a["problem"]}
        for k in result["kaffarats"]:
            if not k["archived"]:
                for a in k["attempts"]:
                    if a["problem"] and a["id"] not in problems:
                        raise FastingConflict(a["problem"])
        await db.commit()
        return result
    finally:
        await db.close()
