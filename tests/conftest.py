import asyncio
import os
from urllib.parse import urlsplit

import asyncpg
import pytest_asyncio

from morio.config import setting
from morio.db import database, migrate


async def prepare(admin: str) -> None:
    conn = await asyncpg.connect(admin)
    try:
        if not await conn.fetchval(
            "select 1 from pg_database where datname='morio_test'"
        ):
            await conn.execute("create database morio_test")
    finally:
        await conn.close()
    await migrate()


def pytest_configure() -> None:
    if setting("ENV") == "production":
        raise ValueError("Use a development environment with isolated test services")
    db = urlsplit(setting("TEST_DATABASE_URL") or setting("DATABASE_URL"))
    cache = urlsplit(
        setting("TEST_REDIS_URL") or setting("REDIS_URL", "redis://localhost")
    )
    if (
        db.scheme not in ("postgres", "postgresql")
        or db.query
        or cache.query
        or cache.scheme not in ("redis", "rediss")
    ):
        raise ValueError("Use simple test service URLs without query overrides")
    os.environ["MORIO_DATABASE_URL"] = db._replace(path="/morio_test").geturl()
    os.environ["MORIO_REDIS_URL"] = cache._replace(path="/15").geturl()
    os.environ["MORIO_AUTH_MODE"] = "dev"
    os.environ["MORIO_ENV"] = "development"
    os.environ["MORIO_TOOL_MODE"] = "mock"
    os.environ.pop("MORIO_OTLP_ENDPOINT", None)
    asyncio.run(prepare(db._replace(path="/postgres").geturl()))


@pytest_asyncio.fixture
async def running_db():
    async with database():
        yield
