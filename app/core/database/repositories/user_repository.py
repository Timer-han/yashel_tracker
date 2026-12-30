from typing import Optional, List
import datetime
from ...date_utils import calculate_age
from ..connection import db_manager
from ..models.user import User
from .fasting_repository import FastingRepository
import logging
logger = logging.getLogger(__name__)

class UserRepository:
    """Репозиторий для работы с пользователями"""

    async def create_user(self, user: User) -> Optional[int]:
        """Создание пользователя"""
        connection = await db_manager.get_connection()
        try:
            cursor = await connection.execute("""
                INSERT INTO users (
                    telegram_id, username, gender, birth_date, city, role,
                    is_registered, prayer_start_date, adult_date, last_activity,
                    fasting_missed_days, fasting_completed_days,
                    hayd_average_days, childbirth_count, childbirth_data,
                    daily_notifications_enabled, language_code
                ) VALUES (?, ?, ?, ?, ?, COALESCE(
                    (SELECT role FROM admins WHERE telegram_id = ? AND is_active = TRUE), ?
                ), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(telegram_id) DO NOTHING
            """, (
                user.telegram_id, user.username, user.gender,
                user.birth_date.isoformat() if user.birth_date else None,
                user.city, user.telegram_id, user.role, user.is_registered,
                user.prayer_start_date.isoformat() if user.prayer_start_date else None,
                user.adult_date.isoformat() if user.adult_date else None,
                user.last_activity,
                user.fasting_missed_days, user.fasting_completed_days,
                user.hayd_average_days, user.childbirth_count, user.childbirth_data,
                user.daily_notifications_enabled, user.language_code
            ))
            await connection.commit()
            return cursor.lastrowid if cursor.rowcount == 1 else None
        finally:
            await connection.close()
    
    async def get_user_by_telegram_id(self, telegram_id: int) -> Optional[User]:
        """Получение пользователя по telegram_id"""
        connection = await db_manager.get_connection()
        try:
            cursor = await connection.execute(
                "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
            )
            row = await cursor.fetchone()
            if not row:
                return None
            
            logger.info(f"Получен пользователь: {dict(row)}")

            dict_row = dict(row)
            
            return User(
                telegram_id=row['telegram_id'],
                username=row['username'],
                gender=row['gender'],
                birth_date=datetime.datetime.strptime(row['birth_date'], "%Y-%m-%d").date() if row['birth_date'] else None,
                city=row['city'],
                role=row['role'],
                is_registered=bool(row['is_registered']),
                prayer_start_date=datetime.datetime.strptime(row['prayer_start_date'], "%Y-%m-%d").date() if row['prayer_start_date'] else None,
                adult_date=datetime.datetime.strptime(row['adult_date'], "%Y-%m-%d").date() if row['adult_date'] else None,
                fasting_missed_days=dict_row.get('fasting_missed_days', 0),
                fasting_completed_days=dict_row.get('fasting_completed_days', 0),
                hayd_average_days=dict_row.get('hayd_average_days'),
                childbirth_count=dict_row.get('childbirth_count', 0),
                childbirth_data=dict_row.get('childbirth_data'),
                daily_notifications_enabled=dict_row.get('daily_notifications_enabled', 1),
                language_code=dict_row.get('language_code') or 'ru'
            )
        finally:
            await connection.close()
    
    async def update_user(self, telegram_id: int, *, reset_fasting: bool = False, **kwargs) -> bool:
        """Обновление пользователя"""
        if {"fasting_missed_days", "fasting_completed_days"} & kwargs.keys():
            raise ValueError("Use FastingRepository to change fasting totals")
        if not kwargs:
            return False
        
        # Преобразуем даты в строки для БД
        for key in ['birth_date', 'prayer_start_date', 'adult_date']:
            if key in kwargs and kwargs[key] is not None:
                if hasattr(kwargs[key], 'isoformat'):
                    kwargs[key] = kwargs[key].isoformat()
        
        # Добавляем updated_at
        kwargs['updated_at'] = datetime.datetime.now().isoformat()
            
        set_clause = ", ".join([f"{key} = ?" for key in kwargs.keys()])
        values = list(kwargs.values()) + [telegram_id]
        
        connection = await db_manager.get_connection()
        try:
            if reset_fasting:
                await connection.execute("PRAGMA foreign_keys=ON")
                await connection.execute("BEGIN IMMEDIATE")
                await FastingRepository.apply_in_transaction(connection, telegram_id, "reset", source="bot")
                await connection.execute("DELETE FROM calendar_entries WHERE user_id = ?", (telegram_id,))
                await connection.execute("DELETE FROM kaffarats WHERE user_id = ?", (telegram_id,))
            await connection.execute(f"""
                UPDATE users SET {set_clause}
                WHERE telegram_id = ?
            """, values)
            await connection.commit()
            return True
        finally:
            await connection.close()

                    # fasting_missed_days=dict_row.get('fasting_missed_days', 0),
                    # fasting_completed_days=dict_row.get('fasting_completed_days', 0),
                    # hayd_average_days=dict_row.get('hayd_average_days'),
                    # childbirth_count=dict_row.get('childbirth_count', 0),
                    # childbirth_data=dict_row.get('childbirth_data')
    async def get_users_by_filters(self, gender: str = None, city: str = None, 
                                   min_age: int = None, max_age: int = None,
                                   exclude_disabled_notifications: bool = False) -> List[User]:
        """Получение пользователей по фильтрам"""
        import logging
        logger = logging.getLogger(__name__)
        
        query = "SELECT * FROM users WHERE is_registered = TRUE"
        params = []
        
        logger.info(f"Начальный запрос: {query}")
        
        if gender:
            query += " AND gender = ?"
            params.append(gender)
            logger.info(f"Добавлен фильтр по полу: {gender}")
        
        if city:
            query += " AND city LIKE ?"
            params.append(f"%{city}%")
            logger.info(f"Добавлен фильтр по городу: {city}")
        
        if exclude_disabled_notifications:
            query += " AND daily_notifications_enabled = 1"
            logger.info("Исключены пользователи с отключенными уведомлениями")
        
        logger.info(f"Финальный запрос: {query}")
        logger.info(f"Параметры: {params}")
        
        connection = await db_manager.get_connection()
        try:
            cursor = await connection.execute(query, params)
            rows = await cursor.fetchall()
            
            logger.info(f"Найдено пользователей в БД (до фильтрации по возрасту): {len(rows)}")
            
            users = []
            for row in rows:
                try:
                    dict_row = dict(row)
                    user = User(
                        telegram_id=row['telegram_id'],
                        username=row['username'],
                        gender=row['gender'],
                        birth_date=datetime.datetime.strptime(row['birth_date'], "%Y-%m-%d").date() if row['birth_date'] else None,
                        city=row['city'],
                        role=row['role'],
                        is_registered=bool(row['is_registered']),
                        prayer_start_date=datetime.datetime.strptime(row['prayer_start_date'], "%Y-%m-%d").date() if row['prayer_start_date'] else None,
                        adult_date=datetime.datetime.strptime(row['adult_date'], "%Y-%m-%d").date() if row['adult_date'] else None,
                        fasting_missed_days=dict_row.get('fasting_missed_days', 0),
                        fasting_completed_days=dict_row.get('fasting_completed_days', 0),
                        hayd_average_days=dict_row.get('hayd_average_days'),
                        childbirth_count=dict_row.get('childbirth_count', 0),
                        childbirth_data=dict_row.get('childbirth_data'),
                        daily_notifications_enabled=dict_row.get('daily_notifications_enabled', 1),
                        language_code=dict_row.get('language_code') or 'ru'
                    )
                    
                    # Фильтрация по возрасту на уровне Python
                    if (min_age is not None or max_age is not None) and user.birth_date:
                        age = calculate_age(user.birth_date)
                        
                        logger.debug(f"Пользователь {user.telegram_id}: возраст {age}")
                        
                        if min_age is not None and age < min_age:
                            logger.debug(f"Пользователь {user.telegram_id} исключен: возраст {age} < {min_age}")
                            continue
                        if max_age is not None and age > max_age:
                            logger.debug(f"Пользователь {user.telegram_id} исключен: возраст {age} > {max_age}")
                            continue
                    
                    users.append(user)
                    logger.debug(f"Добавлен пользователь {user.telegram_id}: {user.gender}, {user.city}")
                    
                except Exception as e:
                    logger.error(f"Ошибка обработки пользователя {row['telegram_id']}: {e}")
                    continue
                
            logger.info(f"Итого пользователей после всех фильтров: {len(users)}")
            return users
            
        except Exception as e:
            logger.error(f"Ошибка в get_users_by_filters: {e}", exc_info=True)
            return []
        finally:
            await connection.close()

    
    async def get_all_registered_users(self) -> List[User]:
        """Получение всех зарегистрированных пользователей"""
        return await self.get_users_by_filters()
    
    async def get_users_with_notifications_enabled(self) -> List[User]:
        """Получение пользователей с включенными уведомлениями"""
        return await self.get_users_by_filters(exclude_disabled_notifications=True)
