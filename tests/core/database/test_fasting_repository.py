import sqlite3

import pytest

from app.core.database.connection import db_manager
from app.core.database.models.user import User
from app.core.database.repositories.fasting_repository import FastingConflict, FastingRepository
from app.core.database.repositories.user_repository import UserRepository


async def test_existing_totals_remain_unchanged_and_old_overcount_can_be_corrected(temp_db):
    await db_manager.initialize_database()
    users, fasting = UserRepository(), FastingRepository()
    await users.create_user(User(123, fasting_missed_days=0, fasting_completed_days=1))
    await db_manager.initialize_database()
    assert await fasting.history(123, 10) == []
    with pytest.raises(FastingConflict):
        await fasting.apply(123, "completed", 1, source="bot")
    change = await fasting.apply(123, "missed", 1, source="bot")
    assert change.completed_before == change.completed_after == 1
    assert change.remaining_before == change.remaining_after == 0
    await fasting.apply(123, "completed", -1, source="web")
    assert (await users.get_user_by_telegram_id(123)).fasting_remaining_days == 1


async def test_history_insert_failure_rolls_back_both_counts_and_profile_reset(temp_db):
    await db_manager.initialize_database()
    users, fasting = UserRepository(), FastingRepository()
    await users.create_user(User(123, is_registered=True, fasting_missed_days=10, fasting_completed_days=4))
    with sqlite3.connect(temp_db) as connection:
        connection.execute("""
            CREATE TRIGGER history_failure BEFORE INSERT ON fasting_history
            BEGIN SELECT RAISE(ABORT, 'write failed'); END
        """)
    with pytest.raises(sqlite3.IntegrityError):
        await fasting.apply(123, "calculation", 30, source="bot", reset_completed=True)
    with pytest.raises(sqlite3.IntegrityError):
        await users.update_user(123, is_registered=False, reset_fasting=True)
    user = await users.get_user_by_telegram_id(123)
    assert (user.fasting_missed_days, user.fasting_completed_days, user.is_registered) == (10, 4, True)
    assert await fasting.history(123, 10) == []


async def test_calculation_and_profile_reset_each_write_one_event(temp_db):
    await db_manager.initialize_database()
    users, fasting = UserRepository(), FastingRepository()
    await users.create_user(User(123, is_registered=True, fasting_missed_days=10, fasting_completed_days=4))
    await fasting.apply(123, "calculation", 30, source="bot", reset_completed=True)
    await users.update_user(123, is_registered=False, reset_fasting=True)
    reset, calculation = await fasting.history(123, 5)
    assert (reset.action, reset.missed_before, reset.missed_after) == ("reset", 30, 0)
    assert (calculation.action, calculation.missed_before, calculation.completed_before) == ("calculation", 10, 4)
    assert (calculation.missed_after, calculation.completed_after) == (30, 0)
