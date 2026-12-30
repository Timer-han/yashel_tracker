"""Shared inclusive dates. See scripts/ramadan-dates.cjs for sources and regeneration."""
from pathlib import Path

PERIODS = [line.split(",") for line in Path(__file__).with_suffix(".csv").read_text().splitlines()]


def is_ramadan(day: str) -> bool:
    return any(first <= day <= last for first, last, _ in PERIODS)
