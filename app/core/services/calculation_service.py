from datetime import date, timedelta
from typing import Dict, List
from ..config import config
from .prayer_calculation import calculate_by_dates

class CalculationService:
    """Улучшенный сервис для расчета намазов с детальной логикой для женщин"""
    
    def calculate_male_prayers_simple(self, maturity_date: date, prayer_start_date: date) -> Dict[str, int]:
        """Простой расчет намазов для мужчин между двумя датами"""
        if maturity_date >= prayer_start_date:
            return {prayer_type: 0 for prayer_type in config.PRAYER_TYPES.keys()}
        
        total_days = (prayer_start_date - maturity_date).days
        
        return {
            'fajr': total_days,
            'zuhr': total_days,
            'asr': total_days,
            'maghrib': total_days,
            'isha': total_days,
            'witr': total_days,
            'zuhr_safar': 0,
            'asr_safar': 0,
            'isha_safar': 0
        }
    
    def calculate_male_prayers_with_breaks(self, maturity_date: date, prayer_start_date: date, break_days: int) -> Dict[str, int]:
        """Расчет намазов для мужчин с учетом перерывов"""
        base_days = (prayer_start_date - maturity_date).days
        total_missed_days = max(0, base_days + break_days)
        
        return {
            'fajr': total_missed_days,
            'zuhr': total_missed_days,
            'asr': total_missed_days,
            'maghrib': total_missed_days,
            'isha': total_missed_days,
            'witr': total_missed_days,
            'zuhr_safar': 0,
            'asr_safar': 0,
            'isha_safar': 0
        }
    
    def calculate_female_prayers_complex(
        self, maturity_date: date, prayer_start_date: date, regular_cycle: bool,
        hayd_data: Dict, births_data: List[Dict] = None, miscarriages_data: List[Dict] = None,
        menopause_date: date = None, *, on_time: Dict[str, int] = None,
    ) -> Dict[str, int]:
        return calculate_by_dates(
            maturity_date, prayer_start_date, regular_cycle, hayd_data, births_data,
            miscarriages_data, menopause_date, on_time=on_time,
        ).counts

    def estimate_maturity_age(self, birth_date: date, is_female: bool) -> date:
        """Оценка даты совершеннолетия"""
        if is_female:
            # Для девочек 8.5 лет
            years_to_add = 8
            days_to_add = int(0.5 * 365)  # Полгода
        else:
            # Для мальчиков 11.5 лет  
            years_to_add = 11
            days_to_add = int(0.5 * 365)  # Полгода
        
        maturity_date = birth_date.replace(year=birth_date.year + years_to_add)
        maturity_date += timedelta(days=days_to_add)
        
        return maturity_date
    
    def format_calculation_summary_female(self, prayers_data: Dict[str, int],
                                          calculation_details: Dict = None) -> str:
        return self.format_calculation_summary(prayers_data, calculation_details)

    def format_calculation_summary(self, prayers_data: Dict[str, int], 
                                   calculation_details: Dict = None) -> str:
        """Форматирование итогов расчета"""
        total_prayers = sum(prayers_data.values())
        
        summary = f"📊 **Результат расчета:**\n\n"
        summary += f"📝 **Всего пропущенных намазов: {total_prayers}**\n\n"
        
        if calculation_details:
            summary += f"📅 Период: с {calculation_details.get('start_date', '')} по {calculation_details.get('end_date', '')}\n"
            if calculation_details.get('excluded_days'):
                summary += f"❌ Исключено дней: {calculation_details['excluded_days']}\n"
            if calculation_details.get('prayer_days'):
                summary += f"✅ Дней для намазов: {calculation_details['prayer_days']}\n"
            summary += "\n"
        
        summary += "**Детализация по намазам:**\n"
        for prayer_type, count in prayers_data.items():
            if count > 0:
                prayer_name = config.PRAYER_TYPES[prayer_type]
                summary += f"🕌 {prayer_name}: {count}\n"
                        
        summary += "\n🤲 Пусть Аллах облегчит тебе восполнение!"
        
        return summary
