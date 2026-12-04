from datetime import date, datetime
from typing import Optional

from ...core.date_utils import calculate_age

def parse_date(date_string: str) -> Optional[date]:
    """Парсинг даты из строки"""
    try:
        return datetime.strptime(date_string, "%d.%m.%Y").date()
    except ValueError:
        return None

def format_date(date_obj: date) -> str:
    """Форматирование даты для отображения"""
    return date_obj.strftime("%d.%m.%Y")

def is_valid_date(date_obj: date, min_age: int = 8, max_age: int = 100) -> bool:
    """Проверка валидности даты рождения"""
    age = calculate_age(date_obj)
    return min_age <= age <= max_age
