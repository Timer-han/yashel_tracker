from typing import List, Dict
from ..database.repositories.prayer_repository import PrayerRepository
from ..database.repositories.user_repository import UserRepository
from ..database.models.prayer import Prayer
from ..config import config

class PrayerService:
    """Сервис для работы с намазами"""
    
    def __init__(self):
        self.prayer_repo = PrayerRepository()
        self.user_repo = UserRepository()
    
    async def set_user_prayers(
        self, telegram_id: int, prayers_data: Dict[str, int], *,
        expected_totals: Dict[str, int] | None = None, reset_completed_from: Dict[str, int] | None = None,
    ) -> bool:
        """Обновляет расчёт, по умолчанию сохраняя восполненные намазы."""
        # Старый калькулятор отправляет все девять типов, подставляя нули для сафар.
        # Явные изменения отдельных типов, включая ноль, принимает индивидуальный ввод.
        safar_types = {key for key in config.PRAYER_TYPES if key.endswith("_safar")}
        if prayers_data.keys() == config.PRAYER_TYPES.keys() and all(prayers_data[key] == 0 for key in safar_types):
            prayers_data = {key: count for key, count in prayers_data.items() if key not in safar_types}
            if expected_totals is not None:
                expected_totals = {key: count for key, count in expected_totals.items() if key not in safar_types}
            if reset_completed_from is not None:
                reset_completed_from = {key: count for key, count in reset_completed_from.items() if key not in safar_types}
        return await self._replace_missed_totals(telegram_id, prayers_data, "set", expected_totals, reset_completed_from)

    async def update_prayer_count(
        self, telegram_id: int, prayer_type: str, change: int, *, expected_counts: tuple[int, int] | None = None,
    ) -> int | None:
        return await self.prayer_repo.change_prayer_count(telegram_id, prayer_type, change, expected_counts=expected_counts)

    async def undo_mark(self, telegram_id: int, prayer_type: str, history_id: int) -> bool:
        return await self.prayer_repo.undo_mark(telegram_id, prayer_type, history_id)

    async def get_user_prayers(self, telegram_id: int) -> List[Prayer]:
        """Получение намазов пользователя"""
        return await self.prayer_repo.get_user_prayers(telegram_id)
    
    async def reset_user_prayers(
        self, telegram_id: int, *, expected_counts: dict[str, tuple[int, int]] | None = None,
    ) -> bool:
        return await self.prayer_repo.reset_user_prayers(telegram_id, expected_counts=expected_counts)
    
    async def get_user_statistics(self, telegram_id: int) -> Dict:
        """Получение статистики пользователя"""
        prayers = await self.get_user_prayers(telegram_id)
        
        total_missed = sum(p.total_missed for p in prayers)
        total_completed = sum(p.completed for p in prayers)
        total_remaining = sum(p.remaining for p in prayers)
        
        prayer_details = {}
        for prayer in prayers:
            prayer_name = config.PRAYER_TYPES.get(prayer.prayer_type, prayer.prayer_type)
            prayer_details[prayer_name] = {
                'total': prayer.total_missed,
                'completed': prayer.completed,
                'remaining': prayer.remaining
            }
        
        return {
            'total_missed': total_missed,
            'total_completed': total_completed,
            'total_remaining': total_remaining,
            'prayers': prayer_details
        }
    
    async def increase_missed_prayers(self, telegram_id: int, prayer_type: str, amount: int = 1) -> int | None:
        return await self.prayer_repo.change_prayer_count(telegram_id, prayer_type, amount, missed=True)

    async def update_specific_prayers(
        self, telegram_id: int, prayers_data: Dict[str, int], *,
        expected_totals: Dict[str, int] | None = None, reset_completed_from: Dict[str, int] | None = None,
    ) -> bool:
        """Обновляет долг только по указанным типам намазов."""
        return await self._replace_missed_totals(telegram_id, prayers_data, "update", expected_totals, reset_completed_from)

    async def _replace_missed_totals(
        self,
        telegram_id: int,
        prayers_data: Dict[str, int],
        action: str,
        expected_totals: Dict[str, int] | None,
        reset_completed_from: Dict[str, int] | None,
    ) -> bool:
        if not await self.user_repo.get_user_by_telegram_id(telegram_id):
            return False
        totals = {key: count for key, count in prayers_data.items() if key in config.PRAYER_TYPES}
        await self.prayer_repo.replace_missed_totals(
            telegram_id, totals, action=action, expected_totals=expected_totals, reset_completed_from=reset_completed_from,
        )
        return True
