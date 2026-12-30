from datetime import datetime, timezone
from typing import List

from aiosqlite import Connection
from ..connection import db_manager
from ..models.prayer_history import PrayerHistory

class PrayerHistoryRepository:
    """Репозиторий для работы с историей намазов"""
    
    async def add_history_record(self, history: PrayerHistory) -> bool:
        """Добавление записи в историю"""
        connection = await db_manager.get_connection()
        try:
            await self.insert_history_record(connection, history)
            await connection.commit()
            return True
        finally:
            await connection.close()
    
    @staticmethod
    async def insert_history_record(connection: Connection, history: PrayerHistory) -> int:
        cursor = await connection.execute("""
            INSERT INTO prayer_history (
                user_id, prayer_type, action, amount,
                previous_value, new_value, comment
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            history.user_id, history.prayer_type, history.action,
            history.amount, history.previous_value, history.new_value,
            history.comment
        ))
        return cursor.lastrowid

    async def get_user_history(
        self, user_id: int, limit: int = 50, *, before_id: int | None = None,
    ) -> List[PrayerHistory]:
        """Продолжаем с предыдущей страницы даже при новых отметках в боте."""
        connection = await db_manager.get_connection()
        try:
            cursor = await connection.execute("""
                SELECT * FROM prayer_history
                WHERE user_id = :user_id AND (
                    :before_id IS NULL OR (created_at, id) < (
                        SELECT created_at, id FROM prayer_history
                        WHERE user_id = :user_id AND id = :before_id
                    )
                )
                ORDER BY created_at DESC, id DESC
                LIMIT :limit
            """, {"user_id": user_id, "before_id": before_id, "limit": limit})
            rows = await cursor.fetchall()
            
            history = []
            for row in rows:
                # SQLite CURRENT_TIMESTAMP хранится в UTC без суффикса часового пояса.
                created_at = datetime.fromisoformat(row['created_at'])
                if created_at.tzinfo is None:
                    created_at = created_at.replace(tzinfo=timezone.utc)
                history.append(PrayerHistory(
                    id=row['id'],
                    created_at=created_at,
                    user_id=row['user_id'],
                    prayer_type=row['prayer_type'],
                    action=row['action'],
                    amount=row['amount'],
                    previous_value=row['previous_value'],
                    new_value=row['new_value'],
                    comment=row['comment']
                ))
            return history
        finally:
            await connection.close()
