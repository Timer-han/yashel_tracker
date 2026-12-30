"""Расчёт по полным дням. Начало периода включено, конец исключён."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction

from ..config import config
from ..database.models.prayer import MAX_PRAYER_COUNT

REGULAR = tuple(key for key in config.PRAYER_TYPES if not key.endswith("_safar"))


class CalculationError(ValueError):
    """Код ошибки ввода, одинаковый для API и бота."""


@dataclass(frozen=True)
class PrayerCalculation:
    counts: dict[str, int]
    period_days: int
    nifas_days: int
    eligible_days: int
    hayd_days: int
    estimated: bool
    used_default_cycle: bool
    on_time: dict[str, int]
    reserve: dict[str, int]


def from_missed_days(days: int) -> dict[str, int]:
    """Введены уже подсчитанные дни пропуска, без повторных вычетов."""
    if type(days) is not int or not 0 <= days <= MAX_PRAYER_COUNT:
        raise CalculationError("invalid_days")
    return {key: days if key in REGULAR else 0 for key in config.PRAYER_TYPES}


def _ordinal(value: date | str) -> int:
    try:
        return (value if isinstance(value, date) else date.fromisoformat(value)).toordinal()
    except (TypeError, ValueError):
        raise CalculationError("event_dates") from None


def _fraction(value) -> Fraction:
    try:
        return Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        raise CalculationError("cycle") from None


@dataclass(frozen=True)
class Cycle:
    hayd: Fraction
    length: Fraction
    default_length: bool = False

    def __post_init__(self):
        if not config.HAYD_MIN_DAYS <= self.hayd <= config.HAYD_MAX_DAYS or self.length - self.hayd < 15:
            raise CalculationError("cycle")

    @classmethod
    def read(cls, data: dict, regular: bool) -> "Cycle":
        sample = data.get("sample")
        if sample is not None:
            if regular or any(data.get(k) is not None for k in ("average_hayd", "cycle_length", "cycles_per_year")):
                raise CalculationError("cycle")
            n = sample.get("cycles")
            if type(n) is not int or n < 1:
                raise CalculationError("cycle")
            return cls(_fraction(sample.get("hayd_days")) / n, _fraction(sample.get("days")) / n)
        hayd = _fraction(data.get("average_hayd"))
        length, frequency = data.get("cycle_length"), data.get("cycles_per_year")
        if length is not None and frequency is not None:
            raise CalculationError("cycle")
        if length is not None:
            return cls(hayd, _fraction(length))
        # Старые клиенты передавали только длительность хайда.
        per_year = _fraction(frequency if frequency is not None else 12)
        if per_year <= 0:
            raise CalculationError("cycle")
        return cls(hayd, 365 / per_year, frequency is None)

    def after(self, event: dict) -> "Cycle":
        h, length = event.get("hayd_after"), event.get("cycle_length_after")
        return Cycle(
            self.hayd if h is None else _fraction(h),
            self.length if length is None else _fraction(length),
            self.default_length and length is None,
        )


@dataclass(frozen=True)
class PregnancyInterval:
    begin: int
    end: int
    nifas_end: int
    resume: int
    data: dict


def without_cycle_details(event: dict) -> dict:
    return {k: v for k, v in event.items()
            if k not in ("cycle_resume_date", "hayd_after", "cycle_length_after")}


def pregnancy_intervals(events: list[dict], *, period_end: int) -> list[PregnancyInterval]:
    """Одна хронология родов и выкидышей. Точное повторение учитываем один раз."""
    by_date = {}
    for event in events:
        begin, end = _ordinal(event.get("conception_date")), _ordinal(event.get("date"))
        n = event.get("nifas_days")
        if begin >= end:
            raise CalculationError("event_dates")
        if begin >= period_end:
            raise CalculationError("conception_range")
        if type(n) is not int or not 0 <= n <= config.NIFAS_MAX_DAYS:
            raise CalculationError("nifas")
        resume = end + n
        if event.get("cycle_resume_date") is not None:
            resume = _ordinal(event["cycle_resume_date"])
            if not end + n <= resume <= period_end:
                raise CalculationError("resume")
        interval = PregnancyInterval(begin, end, end + n, resume, event)
        if end in by_date and interval != by_date[end]:
            raise CalculationError("overlap")
        by_date[end] = interval

    timeline = sorted(by_date.values(), key=lambda item: item.end)
    for previous, current in zip(timeline, timeline[1:]):
        if current.begin < previous.nifas_end:
            raise CalculationError("overlap")
    return timeline


def _cycle_segments(start: int, cutoff: int, events: list[PregnancyInterval]):
    """Дни для оценки и изменения цикла, вступившие в силу до каждого участка."""
    cursor = start
    pending = []
    for event in events:
        if event.begin >= cutoff:
            break
        if event.begin > cursor:
            yield event.begin - cursor, pending
            pending = []
        # Пока паузы пересекаются, дней для оценки нет. Изменения могут
        # вступить в силу в ином порядке, чем сами роды или выкидыши.
        pending.append(event)
        cursor = max(cursor, event.resume)
    if cursor < cutoff:
        yield cutoff - cursor, pending


def calculate_by_dates(
    maturity_date: date, prayer_start_date: date, regular_cycle: bool, hayd_data: dict,
    births_data: list[dict] | None = None, miscarriages_data: list[dict] | None = None,
    menopause_date: date | None = None, *, on_time: dict[str, int] | None = None,
) -> PrayerCalculation:
    start, end = _ordinal(maturity_date), _ordinal(prayer_start_date)
    if end < start:
        raise CalculationError("date_order")
    period = end - start
    cutoff = min(end, max(start, _ordinal(menopause_date))) if menopause_date else end
    estimated = not hayd_data.get("use_total", False)
    entries = [
        {**(event if estimated else without_cycle_details(event)), "kind": kind}
        for kind, group in (("birth", births_data), ("miscarriage", miscarriages_data))
        for event in group or []
    ]
    events = pregnancy_intervals(entries, period_end=end)
    nifas_days = sum(max(0, min(end, e.nifas_end) - max(start, e.end)) for e in events)
    segments = list(_cycle_segments(start, cutoff, events))
    eligible = sum(days for days, _ in segments)
    used_default = False
    if not estimated:
        if any(hayd_data.get(k) is not None for k in ("average_hayd", "cycle_length", "cycles_per_year", "sample")):
            raise CalculationError("hayd_total")
        hayd = hayd_data.get("total_hayd_days")
        if type(hayd) is not int or not 0 <= hayd <= eligible:
            raise CalculationError("hayd_total")
    else:
        if hayd_data.get("total_hayd_days") is not None:
            raise CalculationError("hayd_total")
        cycle = Cycle.read(hayd_data, regular_cycle)
        estimate = Fraction(0)
        for days, changes in segments:
            for event in sorted(changes, key=lambda e: (e.resume, e.end)):
                cycle = cycle.after(event.data)
            estimate += days * cycle.hayd / cycle.length
            used_default |= cycle.default_length
        # Округляем только один раз, без ошибок двоичной арифметики.
        hayd = int(estimate)

    # Беременность и пауза до возврата цикла влияют только на оценку хайда.
    base = period - nifas_days - hayd
    on_time = dict(on_time or {})
    if any(key not in REGULAR or type(n) is not int or not 0 <= n <= base for key, n in on_time.items()):
        raise CalculationError("on_time")
    counts = from_missed_days(base)
    reserve = {}
    for key in REGULAR:
        counts[key] -= on_time.get(key, 0)
        reserve[key] = counts[key] // 100
        counts[key] += reserve[key]
    return PrayerCalculation(counts, period, nifas_days, eligible, hayd, estimated, used_default, on_time, reserve)
