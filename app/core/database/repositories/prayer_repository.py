from typing import List, Optional, Dict

from aiosqlite import Connection
from ..connection import db_manager
from ..models.prayer import Prayer
from ..models.prayer_history import PrayerHistory
from .prayer_history_repository import PrayerHistoryRepository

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

    async def change_prayer_count(self, user_id: int, prayer_type: str, change: int, *, missed: bool = False) -> bool:
        """Сохраняет изменение счётчика и запись истории в одной транзакции."""
        connection = await db_manager.get_connection()
        try:
            await connection.execute("BEGIN IMMEDIATE")
            async with connection.execute("""
                SELECT total_missed, completed FROM prayers WHERE user_id = ? AND prayer_type = ?
            """, (user_id, prayer_type)) as cursor:
                existing = await cursor.fetchone()

            total_missed, completed = tuple(existing) if existing is not None else (0, 0)
            if missed:
                previous = total_missed
                total_missed = new = max(0, total_missed + change)
                action = 'add_missed'
                comment = 'Увеличение пропущенных намазов'
            else:
                previous = completed
                action = 'add' if change > 0 else 'remove'
                comment = None
                if existing is None:
                    total_missed = new = max(0, change)
                else:
                    completed = new = max(0, completed + change)

            await self._upsert_prayer(connection, user_id, prayer_type, total_missed, completed)
            await PrayerHistoryRepository.insert_history_record(connection, PrayerHistory(
                user_id=user_id, prayer_type=prayer_type, action=action,
                amount=abs(change), previous_value=previous, new_value=new, comment=comment,
            ))
            await connection.commit()
            return True
        finally:
            await connection.close()

    async def reset_user_prayers(self, user_id: int) -> bool:
        """Сброс всех намазов пользователя"""
        connection = await db_manager.get_connection()
        try:
            await connection.execute("DELETE FROM prayers WHERE user_id = ?", (user_id,))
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
                       SUM(total_missed - completed) as total_remaining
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