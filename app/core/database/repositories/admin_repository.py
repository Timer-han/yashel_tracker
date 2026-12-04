from typing import List, Optional
from ...config import config
from ..connection import db_manager
from ..models.admin import Admin

class AdminRepository:
    """Репозиторий для работы с администраторами"""
    
    async def add_admin(self, admin: Admin) -> bool:
        """Добавление администратора"""
        connection = await db_manager.get_connection()
        try:
            cursor = await connection.execute("""
                INSERT INTO admins (telegram_id, role, added_by, is_active)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    role = excluded.role, added_by = excluded.added_by,
                    is_active = excluded.is_active, updated_at = CURRENT_TIMESTAMP
                WHERE admins.is_active = FALSE
            """, (admin.telegram_id, admin.role, admin.added_by, admin.is_active))
            if cursor.rowcount == 0:
                return False
            if admin.is_active:
                await connection.execute("""
                    UPDATE users SET role = ?, updated_at = CURRENT_TIMESTAMP WHERE telegram_id = ?
                """, (admin.role, admin.telegram_id))
            await connection.commit()
            return True
        finally:
            await connection.close()
    
    async def get_admin(self, telegram_id: int) -> Optional[Admin]:
        """Получение администратора по telegram_id"""
        connection = await db_manager.get_connection()
        try:
            cursor = await connection.execute("""
                SELECT * FROM admins WHERE telegram_id = ? AND is_active = TRUE
            """, (telegram_id,))
            row = await cursor.fetchone()
            if not row:
                return None
            
            return Admin(
                telegram_id=row['telegram_id'],
                role=row['role'],
                added_by=row['added_by'],
                is_active=row['is_active']
            )
        finally:
            await connection.close()
    
    async def remove_admin(self, telegram_id: int) -> bool:
        """Удаление администратора"""
        connection = await db_manager.get_connection()
        try:
            cursor = await connection.execute("""
                UPDATE admins SET is_active = FALSE, updated_at = CURRENT_TIMESTAMP
                WHERE telegram_id = ? AND is_active = TRUE
            """, (telegram_id,))
            if cursor.rowcount == 0:
                return False
            await connection.execute("""
                UPDATE users SET role = ?, updated_at = CURRENT_TIMESTAMP WHERE telegram_id = ?
            """, (config.Roles.USER, telegram_id))
            await connection.commit()
            return True
        finally:
            await connection.close()
    
    async def get_all_admins(self) -> List[Admin]:
        """Получение всех активных администраторов"""
        connection = await db_manager.get_connection()
        try:
            cursor = await connection.execute("""
                SELECT * FROM admins WHERE is_active = TRUE ORDER BY created_at
            """)
            rows = await cursor.fetchall()
            
            admins = []
            for row in rows:
                admins.append(Admin(
                    telegram_id=row['telegram_id'],
                    role=row['role'],
                    added_by=row['added_by'],
                    is_active=row['is_active']
                ))
            return admins
        finally:
            await connection.close()
