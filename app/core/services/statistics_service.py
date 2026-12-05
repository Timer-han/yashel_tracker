from datetime import date, datetime, time, timedelta, timezone
from typing import Dict

import pytz

from ..database.repositories.prayer_repository import PrayerRepository
from ..database.repositories.statistics_repository import StatisticsRepository
from ..database.repositories.user_repository import UserRepository
from ..date_utils import calculate_age

STATISTICS_TIMEZONE = pytz.timezone("Europe/Moscow")
STATISTICS_PRESETS = (7, 30, 90)

class StatisticsService:
    """Сервис для работы со статистикой"""
    
    def __init__(self):
        self.prayer_repo = PrayerRepository()
        self.user_repo = UserRepository()
        self.statistics_repo = StatisticsRepository()

    @staticmethod
    def recent_dates(days: int) -> tuple[date, date]:
        today = datetime.now(STATISTICS_TIMEZONE).date()
        return today - timedelta(days=days - 1), today

    async def get_period_statistics(self, start_date: date, end_date: date) -> dict[str, date | int]:
        # Both requested dates are inclusive. SQLite stores event timestamps in UTC.
        if not date.min < start_date <= end_date < date.max:
            raise ValueError("invalid_statistics_period")

        start = STATISTICS_TIMEZONE.localize(datetime.combine(start_date, time.min)).astimezone(timezone.utc)
        end = STATISTICS_TIMEZONE.localize(datetime.combine(end_date + timedelta(days=1), time.min)).astimezone(timezone.utc)
        counts = await self.statistics_repo.get_period_counts(
            start.replace(tzinfo=None).isoformat(sep=" ", timespec="seconds"),
            end.replace(tzinfo=None).isoformat(sep=" ", timespec="seconds"),
        )
        return {"start_date": start_date, "end_date": end_date, **counts}
    
    async def get_global_statistics(self) -> Dict:
        """Получение глобальной статистики"""
        stats = await self.prayer_repo.get_statistics()
        
        # Добавляем информацию о пользователях
        all_users = await self.user_repo.get_all_registered_users()
        
        user_stats = {
            'total_registered': len(all_users),
            'by_gender': {},
            'by_city': {},
            'by_age_group': {}
        }
        
        for user in all_users:
            # Статистика по полу
            if user.gender:
                user_stats['by_gender'][user.gender] = user_stats['by_gender'].get(user.gender, 0) + 1
            
            # Статистика по городу
            if user.city:
                user_stats['by_city'][user.city] = user_stats['by_city'].get(user.city, 0) + 1
            
            # Статистика по возрастным группам
            if user.birth_date:
                age = calculate_age(user.birth_date)
                age_group = self._get_age_group(age)
                user_stats['by_age_group'][age_group] = user_stats['by_age_group'].get(age_group, 0) + 1
        
        return {
            **stats,
            'user_statistics': user_stats
        }
    
    def _get_age_group(self, age: int) -> str:
        """Определение возрастной группы"""
        if age < 18:
            return "До 18"
        elif age < 25:
            return "18-24"
        elif age < 35:
            return "25-34"
        elif age < 45:
            return "35-44"
        elif age < 55:
            return "45-54"
        else:
            return "55+"
