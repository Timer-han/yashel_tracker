from datetime import date


def calculate_age(birth_date: date, reference_date: date | None = None) -> int:
    """Возвращает возраст в полных годах на указанную дату."""
    if reference_date is None:
        reference_date = date.today()

    age = reference_date.year - birth_date.year
    if (reference_date.month, reference_date.day) < (birth_date.month, birth_date.day):
        age -= 1
    return age
