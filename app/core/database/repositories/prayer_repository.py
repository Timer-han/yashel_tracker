from typing import List, Optional, Dict

from aiosqlite import Connection
from ..connection import db_manager
from ..models.prayer import MAX_PRAYER_COUNT, Prayer
from ..models.prayer_history import PrayerHistory
from .prayer_history_repository import PrayerHistoryRepository


class PrayerTotalsChanged(Exception):
    """The stored totals changed after the user reviewed the calculation."""


class PrayerRepository:
    """Репозиторий для работы с намазами"""
    
    async def create_or_update_prayer(self, user_id: int, prayer_type: str, 
                                      total_missed: int = 0, completed: int = 0) -> bool:
        """Создание или обновление намаза"""
        connection = await db_manager.get_connection()
        try:
            await self._upsert_prayer(connection, user_id, prayer_type, total_missed, completed)
            await connection.commit()
            return True
        finally:
            await connection.close()

    async def replace_missed_totals(
        self,
        user_id: int,
        totals: Dict[str, int],
        *,
        action: str,
        expected_totals: Optional[Dict[str, int]] = None,
        reset_completed_from: Optional[Dict[str, int]] = None,
    ) -> None:
        """A reset requires an explicit snapshot of both counters for every affected type."""
        if reset_completed_from is not None and (
            expected_totals is None or expected_totals.keys() != totals.keys()
            or reset_completed_from.keys() != totals.keys()
        ):
            raise ValueError("Incomplete prayer reset preview")
        connection = await db_manager.get_connection()
        try:
            await connection.execute("BEGIN IMMEDIATE")
            async with connection.execute(
                "SELECT prayer_type, total_missed, completed FROM prayers WHERE user_id = ?", (user_id,)
            ) as cursor:
                previous = {row["prayer_type"]: (row["total_missed"], row["completed"]) for row in await cursor.fetchall()}

            for key, count in totals.items():
                old, completed = previous.get(key, (0, 0))
                if expected_totals is not None and expected_totals.get(key) != old:
                    raise PrayerTotalsChanged()
                if reset_completed_from is not None and reset_completed_from[key] != completed:
                    raise PrayerTotalsChanged()

                reset = reset_completed_from is not None and completed > 0
                changed = key not in previous or old != count
                if not changed and not reset:
                    continue
                await self._upsert_prayer(connection, user_id, key, count, 0 if reset else completed)
                if changed:
                    await PrayerHistoryRepository.insert_history_record(connection, PrayerHistory(
                        user_id=user_id, prayer_type=key, action=action, amount=count,
                        previous_value=old, new_value=count,
                        comment="Пересчёт пропущенных намазов" if action == "set" else "Индивидуальное обновление количества",
                    ))
                if reset:
                    await PrayerHistoryRepository.insert_history_record(connection, PrayerHistory(
                        user_id=user_id, prayer_type=key, action="reset_completed", amount=completed,
                        previous_value=completed, new_value=0, comment="Сброс восполненных при пересчёте",
                    ))
            await connection.commit()
        finally:
            await connection.close()

    async def get_user_prayers(self, user_id: int) -> List[Prayer]:
        """Получение всех намазов пользователя"""
        connection = await db_manager.get_connection()
        try:
            cursor = await connection.execute("""
                SELECT * FROM prayers WHERE user_id = ?
            """, (user_id,))
            rows = await cursor.fetchall()
            
            prayers = []
            for row in rows:
                prayers.append(Prayer(
                    user_id=row['user_id'],
                    prayer_type=row['prayer_type'],
                    total_missed=row['total_missed'],
                    completed=row['completed']
                ))
            return prayers
        finally:
            await connection.close()
    
    async def get_prayer(self, user_id: int, prayer_type: str) -> Optional[Prayer]:
        """Получение конкретного намаза"""
        connection = await db_manager.get_connection()
        try:
            cursor = await connection.execute("""
                SELECT * FROM prayers WHERE user_id = ? AND prayer_type = ?
            """, (user_id, prayer_type))
            row = await cursor.fetchone()
            if not row:
                return None
            
            return Prayer(
                user_id=row['user_id'],
                prayer_type=row['prayer_type'],
                total_missed=row['total_missed'],
                completed=row['completed']
            )
        finally:
            await connection.close()
    
    @staticmethod
    async def _upsert_prayer(
        connection: Connection, user_id: int, prayer_type: str, total_missed: int, completed: int,
    ) -> None:
        await connection.execute("""
            INSERT INTO prayers (user_id, prayer_type, total_missed, completed)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, prayer_type) DO UPDATE SET
                total_missed = excluded.total_missed, completed = excluded.completed,
                updated_at = CURRENT_TIMESTAMP
        """, (user_id, prayer_type, total_missed, completed))

    async def change_prayer_count(
        self, user_id: int, prayer_type: str, change: int, *, missed: bool = False,
        expected_counts: tuple[int, int] | None = None,
    ) -> int | None:
        """Return the history ID for undo, or None when the action no longer applies."""
        connection = await db_manager.get_connection()
        try:
            await connection.execute("BEGIN IMMEDIATE")
            async with connection.execute("""
                SELECT total_missed, completed FROM prayers WHERE user_id = ? AND prayer_type = ?
            """, (user_id, prayer_type)) as cursor:
                existing = await cursor.fetchone()

            total_missed, completed = tuple(existing) if existing is not None else (0, 0)
            if expected_counts is not None and expected_counts != (total_missed, completed):
                return None
            if missed:
                if change <= 0 or total_missed + change > MAX_PRAYER_COUNT:
                    return None
                previous = total_missed
                total_missed = new = total_missed + change
                action = 'add_missed'
            else:
                if not change or (change > 0 and completed + change > total_missed):
                    return None
                previous = completed
                completed = new = max(0, completed + change)
                if new == previous:
                    return None
                action = 'add' if change > 0 else 'remove'

            await self._upsert_prayer(connection, user_id, prayer_type, total_missed, completed)
            history_id = await PrayerHistoryRepository.insert_history_record(connection, PrayerHistory(
                user_id=user_id, prayer_type=prayer_type, action=action,
                amount=abs(new - previous), previous_value=previous, new_value=new,
                comment='Увеличение пропущенных намазов' if missed else None,
            ))
            await connection.commit()
            return history_id
        finally:
            await connection.close()

    async def undo_mark(self, user_id: int, prayer_type: str, history_id: int) -> bool:
        """Only the latest mark for this user and prayer can be undone, once."""
        connection = await db_manager.get_connection()
        try:
            await connection.execute("BEGIN IMMEDIATE")
            async with connection.execute("""
                SELECT id, action, previous_value, new_value FROM prayer_history
                WHERE user_id = ? AND prayer_type IN (?, 'all') ORDER BY id DESC LIMIT 1
            """, (user_id, prayer_type)) as cursor:
                mark = await cursor.fetchone()
            if not mark or mark["id"] != history_id or mark["action"] not in ("add", "add_missed"):
                return False
            missed = mark["action"] == "add_missed"
            column = "total_missed" if missed else "completed"
            old, new = mark["previous_value"], mark["new_value"]
            result = await connection.execute(f"""
                UPDATE prayers SET {column} = ?, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ? AND prayer_type = ? AND {column} = ?
            """, (old, user_id, prayer_type, new))
            if result.rowcount != 1:
                return False
            await PrayerHistoryRepository.insert_history_record(connection, PrayerHistory(
                user_id=user_id, prayer_type=prayer_type, action="undo_missed" if missed else "undo_completed",
                amount=new - old, previous_value=new, new_value=old, comment="Отмена последней отметки",
            ))
            await connection.commit()
            return True
        finally:
            await connection.close()

    async def reset_user_prayers(
        self, user_id: int, *, expected_counts: dict[str, tuple[int, int]] | None = None,
    ) -> bool:
        """Сверяем все счётчики и записываем сброс в той же транзакции."""
        connection = await db_manager.get_connection()
        try:
            await connection.execute("BEGIN IMMEDIATE")
            if expected_counts is not None:
                async with connection.execute(
                    "SELECT prayer_type, total_missed, completed FROM prayers WHERE user_id = ?", (user_id,)
                ) as cursor:
                    current = {key: (missed, done) for key, missed, done in await cursor.fetchall()}
                if current != expected_counts:
                    raise PrayerTotalsChanged()
            await connection.execute("DELETE FROM prayers WHERE user_id = ?", (user_id,))
            await PrayerHistoryRepository.insert_history_record(connection, PrayerHistory(
                user_id=user_id, prayer_type="all", action="reset", amount=0,
                previous_value=0, new_value=0, comment="Сброс счётчиков намазов",
            ))
            await connection.commit()
            return True
        finally:
            await connection.close()
    
    async def get_statistics(self) -> Dict:
        """Получение общей статистики"""
        connection = await db_manager.get_connection()
        try:
            # Общее количество пользователей с намазами
            cursor = await connection.execute("""
                SELECT COUNT(DISTINCT user_id) as total_users FROM prayers
            """)
            total_users = (await cursor.fetchone())['total_users']
            
            # Статистика по типам намазов
            cursor = await connection.execute("""
                SELECT prayer_type, 
                       SUM(total_missed) as total_missed,
                       SUM(completed) as total_completed,
                       SUM(MAX(0, total_missed - completed)) as total_remaining
                FROM prayers 
                GROUP BY prayer_type
            """)
            prayer_stats = await cursor.fetchall()
            
            return {
                'total_users': total_users,
                'prayer_statistics': [dict(row) for row in prayer_stats]
            }
        finally:
            await connection.close()
