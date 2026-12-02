import asyncio
from datetime import datetime, timedelta

from app.core.database.connection import db_manager
from app.core.database.models.user import User
from app.core.database.models.web_login_code import WebLoginCode
from app.core.database.repositories.user_repository import UserRepository
from app.core.database.repositories.web_login_code_repository import WebLoginCodeRepository


async def setup_user(telegram_id: int = 200):
    await db_manager.initialize_database()
    await UserRepository().create_user(User(telegram_id=telegram_id, username="user"))


async def test_consume_code_returns_owner_of_unexpired_unused_code(temp_db):
    await setup_user()
    repo = WebLoginCodeRepository()
    await repo.create_code(WebLoginCode(
        telegram_id=200, code="482913", expires_at=datetime.now() + timedelta(minutes=10)
    ))

    assert await repo.consume_code("482913") == 200


async def test_consume_code_ignores_expired_code(temp_db):
    await setup_user()
    repo = WebLoginCodeRepository()
    await repo.create_code(WebLoginCode(
        telegram_id=200, code="111111", expires_at=datetime.now() - timedelta(minutes=1)
    ))

    assert await repo.consume_code("111111") is None


async def test_only_one_concurrent_attempt_can_consume_a_code(temp_db):
    await setup_user()
    repo = WebLoginCodeRepository()
    await repo.create_code(WebLoginCode(
        telegram_id=200, code="222222", expires_at=datetime.now() + timedelta(minutes=10)
    ))

    first, second = await asyncio.gather(repo.consume_code("222222"), repo.consume_code("222222"))

    assert {first, second} == {200, None}


async def test_consume_code_returns_none_for_unknown_code(temp_db):
    await setup_user()
    repo = WebLoginCodeRepository()

    assert await repo.consume_code("000000") is None


async def test_code_cannot_be_issued_again_until_expiration(temp_db):
    await setup_user()
    repo = WebLoginCodeRepository()
    code = WebLoginCode(
        telegram_id=200, code="333333", expires_at=datetime.now() + timedelta(minutes=10)
    )

    first, second = await asyncio.gather(repo.create_code(code), repo.create_code(code))
    assert sum(created is not None for created in (first, second)) == 1
    assert await repo.consume_code("333333") == 200
    assert await repo.create_code(code) is None
