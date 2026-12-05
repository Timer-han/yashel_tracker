from ..connection import db_manager


class StatisticsRepository:
    async def get_period_counts(self, start: str, end: str) -> dict[str, int]:
        connection = await db_manager.get_connection()
        try:
            async with connection.execute("""
                SELECT
                    (SELECT COUNT(*) FROM users WHERE created_at >= ? AND created_at < ?) AS new_accounts,
                    COUNT(DISTINCT user_id) AS prayer_users,
                    COUNT(*) AS prayer_events,
                    COUNT(CASE WHEN action = 'add' THEN 1 END) AS completion_events
                FROM prayer_history
                WHERE created_at >= ? AND created_at < ?
            """, (start, end, start, end)) as cursor:
                return dict(await cursor.fetchone())
        finally:
            await connection.close()
