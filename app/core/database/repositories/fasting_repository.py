from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Literal

import aiosqlite

from ..connection import db_manager
from ...ramadan import is_ramadan


FastingAction = Literal["completed", "missed", "manual", "calculation", "reset"]
FastingSource = Literal["bot", "web"]


def calendar_today():
    return datetime.now(timezone(timedelta(hours=3))).date()


class FastingConflict(Exception):
    """Счётчики изменились или для отметки не хватает пропущенных дней."""


@dataclass(frozen=True)
class FastingChange:
    action: FastingAction
    source: FastingSource
    missed_before: int
    missed_after: int
    completed_before: int
    completed_after: int

    @property
    def remaining_before(self) -> int:
        return max(0, self.missed_before - self.completed_before)

    @property
    def remaining_after(self) -> int:
        return max(0, self.missed_after - self.completed_after)

    @property
    def changed(self) -> bool:
        return self.missed_before != self.missed_after or self.completed_before != self.completed_after


@dataclass(frozen=True)
class FastingEvent(FastingChange):
    id: int
    created_at: datetime


class FastingRepository:
    async def apply(
        self, user_id: int, action: FastingAction, amount: int = 0, *,
        source: FastingSource, reset_completed: bool = False, expected: tuple[int, int] | None = None,
    ) -> FastingChange:
        connection = await db_manager.get_connection()
        try:
            await connection.execute("BEGIN IMMEDIATE")
            result = await self.apply_in_transaction(
                connection, user_id, action, amount, source=source, reset_completed=reset_completed, expected=expected,
            )
            await connection.commit()
            return result
        finally:
            await connection.close()

    @staticmethod
    async def apply_in_transaction(
        connection: aiosqlite.Connection, user_id: int, action: FastingAction, amount: int = 0, *,
        source: FastingSource, reset_completed: bool = False, expected: tuple[int, int] | None = None,
        calendar_edit: bool = False,
    ) -> FastingChange:
        """Считываем исходные числа под блокировкой записи, в том числе при сбросе профиля."""
        async with connection.execute("""
            SELECT COALESCE(fasting_missed_days, 0), COALESCE(fasting_completed_days, 0)
            FROM users WHERE telegram_id = ?
        """, (user_id,)) as cursor:
            row = await cursor.fetchone()
        if row is None or (expected is not None and tuple(row) != expected):
            raise FastingConflict()

        old_missed, old_completed = row
        missed, completed = old_missed, old_completed
        if action == "completed":
            completed = max(0, completed + amount)
        elif action == "missed":
            missed = max(0, missed + amount)
        elif action in {"manual", "calculation"}:
            missed = amount
            if reset_completed:
                completed = 0
        elif action == "reset":
            missed, completed = 0, 0
        else:
            raise ValueError("Unknown fasting action")

        # Старые записи с лишними восполнениями можно исправить, но не ухудшить.
        if completed - missed > max(0, old_completed - old_missed) or not 0 <= missed <= 2**63 - 1:
            raise FastingConflict()

        change = FastingChange(action, source, old_missed, missed, old_completed, completed)
        if action in ("reset", "manual", "calculation") or (
            not calendar_edit and missed < old_missed
        ):
            # A replacement total no longer identifies individual dates to subtract on undo.
            await connection.execute(
                "UPDATE calendar_entries SET kind='missed' WHERE user_id=? AND kind='counted'", (user_id,))
        today = calendar_today().isoformat()
        if not calendar_edit and completed > old_completed and amount == 1 and not is_ramadan(today):
            # One tap can fill today. Batch entries and additional taps remain undated.
            await connection.execute(
                """INSERT OR IGNORE INTO calendar_entries(user_id,day,kind)
                   SELECT ?, ?, 'regular' WHERE NOT EXISTS (
                     SELECT 1 FROM kaffarat_attempts a JOIN kaffarats k ON a.kaffarat_id=k.id
                     WHERE k.user_id=? AND k.archived_at IS NULL
                       AND ? BETWEEN a.start_day AND date(a.start_day,'+59 days')
                       AND NOT EXISTS (SELECT 1 FROM kaffarat_days d JOIN calendar_entries e ON e.id=d.entry_id
                                       WHERE d.attempt_id=a.id AND e.kind='skip' AND e.day < ?)
                   )""", (user_id, today, user_id, today, today),
            )
        if not calendar_edit and completed < old_completed:
            # Consume undated entries first, then remove the newest dates.
            await connection.execute("""
                DELETE FROM calendar_entries WHERE user_id = ? AND kind = 'regular' AND day IN (
                    SELECT day FROM calendar_entries WHERE user_id = ? AND kind = 'regular'
                    ORDER BY day DESC LIMIT -1 OFFSET ?
                )
            """, (user_id, user_id, completed))
        if change.changed:
            await connection.execute("""
                UPDATE users SET fasting_missed_days = ?, fasting_completed_days = ?,
                    updated_at = CURRENT_TIMESTAMP WHERE telegram_id = ?
            """, (missed, completed, user_id))
            await connection.execute("""
                INSERT INTO fasting_history (
                    user_id, action, source, missed_before, missed_after, completed_before, completed_after
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (user_id, action, source, old_missed, missed, old_completed, completed))
        return change

    async def history(self, user_id: int, limit: int, before_id: int | None = None) -> list[FastingEvent]:
        query = """
            SELECT id, action, source, missed_before, missed_after, completed_before,
                   completed_after, created_at
            FROM fasting_history WHERE user_id = ?
        """
        params = [user_id]
        if before_id is not None:
            query += " AND id < ?"
            params.append(before_id)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        connection = await db_manager.get_connection()
        try:
            async with connection.execute(query, params) as cursor:
                events = []
                for row in await cursor.fetchall():
                    fields = dict(row)
                    fields["created_at"] = datetime.fromisoformat(row["created_at"]).replace(tzinfo=timezone.utc)
                    events.append(FastingEvent(**fields))
                return events
        finally:
            await connection.close()
