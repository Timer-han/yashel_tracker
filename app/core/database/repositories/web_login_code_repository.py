from datetime import datetime
from typing import Optional
from ..connection import db_manager
from ..models.web_login_code import WebLoginCode


class WebLoginCodeRepository:
    """Репозиторий для одноразовых кодов входа на сайт"""

    async def create_code(self, code: WebLoginCode) -> Optional[int]:
        """Создание кода, если это значение не выдавалось до истечения срока."""
        connection = await db_manager.get_connection()
        try:
            now = datetime.now().isoformat()
            cursor = await connection.execute("""
                INSERT INTO web_login_codes (telegram_id, code, expires_at)
                SELECT ?, ?, ?
                WHERE NOT EXISTS (
                    SELECT 1 FROM web_login_codes
                    WHERE code = ? AND expires_at > ?
                )
            """, (code.telegram_id, code.code, code.expires_at.isoformat(), code.code, now))
            await connection.commit()
            return cursor.lastrowid if cursor.rowcount == 1 else None
        finally:
            await connection.close()

    async def consume_code(self, code: str) -> Optional[int]:
        """Одной операцией погашает действующий код и возвращает владельца."""
        connection = await db_manager.get_connection()
        try:
            now = datetime.now().isoformat()
            cursor = await connection.execute("""
                UPDATE web_login_codes SET used_at = ?
                WHERE code = ? AND used_at IS NULL AND expires_at > ?
                RETURNING telegram_id
            """, (now, code, now))
            rows = await cursor.fetchall()
            await connection.commit()
            # Ранее созданные совпадающие коды аннулируем без выбора аккаунта.
            return rows[0]["telegram_id"] if len(rows) == 1 else None
        finally:
            await connection.close()
