import json
import secrets
import ssl
from urllib.parse import urlsplit
from uuid import uuid4

import asyncpg
import boto3
import httpx
import pytest
import redis.asyncio as redis

from morio.config import managed_values, redis_options, setting
from morio.db import connection_options, database, grant_runtime, pool
from morio.monitor import aggregate, incidents, notify, snapshot, validate_monitor


@pytest.fixture
def manager(monkeypatch):
    payload = {}

    class Manager:
        def get_secret_value(self, SecretId):
            assert SecretId == "runtime"
            return {"SecretString": json.dumps(payload)}

    def client(name, **kwargs):
        assert name == "secretsmanager" and kwargs["region_name"] == "us-east-1"
        return Manager()

    monkeypatch.setattr(boto3, "client", client)
    monkeypatch.setenv("MORIO_AWS_REGION", "us-east-1")
    monkeypatch.setenv("MORIO_SECRET_ID", "runtime")
    managed_values.cache_clear()
    yield payload
    managed_values.cache_clear()


def test_managed_only(monkeypatch, manager):
    manager.update(
        API_KEY="managed",
        DATABASE_URL="postgresql://morio_api@host/db?sslmode=disable",
        REDIS_URL="redis://plaintext",
    )
    monkeypatch.setenv("MORIO_ENV", "production")
    monkeypatch.setenv("MORIO_API_KEY", "local")
    assert setting("API_KEY") == "managed"
    assert setting("JWT_SECRET") == ""
    with pytest.raises(ValueError):
        connection_options()
    with pytest.raises(ValueError):
        redis_options()
    with pytest.raises(ValueError):
        validate_monitor()


@pytest.mark.asyncio
async def test_alerts(manager, monkeypatch):
    client = redis.from_url(setting("REDIS_URL"), decode_responses=True)
    # Synthetic timestamp keeps these counters separate from running services.
    now = 86400 * 100000 + 600
    keys = [f"morio:minute:{now // 60}", f"morio:day:{now // 86400}"]
    try:
        await client.delete(*keys)
        await aggregate(
            client,
            {
                "status": 200,
                "stream_error": True,
                "latency_ms": 31000,
                "quota_errors": 2,
                "usd": 9,
                "cost_complete": False,
            },
            now,
        )
        data = await snapshot(client, now + 60)
        assert data["incomplete"] == 1
        flags = incidents(data, 10)
        assert set(flags) == {"slow", "errors", "daily_cost", "quota"}
        assert incidents(await snapshot(client, now + 301), 10) == ["daily_cost"]
        assert not incidents(await snapshot(client, now + 86400), 10)
        manager.update(
            ALERT_URL="https://alerts.example.org",
            REDIS_URL="rediss://cache.example.org",
        )
        monkeypatch.setenv("MORIO_ENV", "production")
        monkeypatch.setenv("MORIO_DAILY_BUDGET_USD", "10")
        validate_monitor()
        assert redis_options()["ssl_check_hostname"] is True

        async def provider(self, request, **kwargs):
            assert json.loads(request.content) == {
                "service": "morio",
                "alerts": flags,
                "metrics": data,
            }
            return httpx.Response(204, request=request)

        monkeypatch.setattr(httpx.AsyncClient, "send", provider)
        await notify(flags, data)
    finally:
        await client.delete(*keys)
        await client.aclose()


@pytest.mark.asyncio
@pytest.mark.skipif(
    not setting("TEST_CA"), reason="Run scripts/test-tls.sh on the disposable CI server"
)
async def test_tls_runtime(monkeypatch, manager):
    dsn = setting("DATABASE_URL")
    target = urlsplit(dsn)
    password = secrets.token_hex(32)
    admin = await asyncpg.connect(dsn)
    try:
        await admin.execute(f"create role morio_api login password '{password}'")
        try:
            await grant_runtime(admin)
            manager["DATABASE_URL"] = target._replace(
                netloc=f"morio_api:{password}@" + target.netloc.split("@")[-1]
            ).geturl()
            monkeypatch.setenv("MORIO_ENV", "production")
            with pytest.raises(ssl.SSLCertVerificationError):
                await asyncpg.connect(**connection_options())
            monkeypatch.setenv("MORIO_PG_CA", setting("TEST_CA"))
            async with database():
                c = pool()
                assert await c.fetchval("select current_user") == "morio_api"
                await c.fetch("select * from chunks where access_level <= $1", 1)
                await c.fetch("select name from migrations")
                key = uuid4()
                async with c.acquire() as conn, conn.transaction():
                    await conn.execute(
                        "insert into audit(id,status) values($1,'pending')", key
                    )
                    await conn.fetchrow(
                        "select * from audit where id=$1 for update", key
                    )
                    await conn.execute(
                        "update audit set status='approved',approved=now() where id=$1",
                        key,
                    )
                    await conn.execute(
                        "insert into sessions(owner,level,id) values('alice',1,$1)", key
                    )
                    await conn.execute("delete from sessions where id=$1", key)
                for sql in (
                    "delete from chunks",
                    "update audit set args='replacement'",
                    "create table forbidden(id int)",
                    "delete from migrations",
                ):
                    with pytest.raises(asyncpg.InsufficientPrivilegeError):
                        await c.execute(sql)
        finally:
            await admin.execute("drop owned by morio_api; drop role morio_api")
    finally:
        await admin.close()
