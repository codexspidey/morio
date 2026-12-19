import asyncio
import json
from types import SimpleNamespace as Obj
from uuid import uuid4

import httpx
import litellm
import pytest

from morio.auth import User
from morio.db import pool
from morio.http import MAX_BODY, origins
from morio.main import app, delete_history, lifespan
from morio.providers import complete
from morio.retention import purge
from morio.retrieval import embed


@pytest.mark.asyncio
async def test_lifespan_and_http(caplog):
    async def chunks():
        yield b"x" * MAX_BODY
        yield b"x"

    async with (
        lifespan(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client,
    ):
        db = pool()
        assert (await client.get("/ready")).status_code == 200
        assert pool() is db
        r = await client.post(
            "/chat?code=private-code",
            content=chunks(),
            headers={"Origin": "https://unknown.invalid"},
        )
        assert r.status_code == 413
        assert r.headers["x-content-type-options"] == "nosniff"
        assert "access-control-allow-origin" not in r.headers
        logs = [r.message for r in caplog.records if r.name == "morio.requests"]
        assert "private-code" not in "".join(logs)
        assert json.loads(logs[-1])["status"] == 413
    assert db.is_closing()
    with pytest.raises(RuntimeError):
        pool()


def test_allowlist(monkeypatch):
    monkeypatch.setenv("MORIO_ENV", "production")
    monkeypatch.setenv("MORIO_CORS_ORIGINS", "https://app.example.org")
    assert origins() == ["https://app.example.org"]
    for bad in ("*", "http://app.example.org", "https://*.example.org"):
        monkeypatch.setenv("MORIO_CORS_ORIGINS", bad)
        with pytest.raises(ValueError):
            origins()


@pytest.mark.asyncio
async def test_purge_and_deletion(running_db):
    sid = uuid4()
    owner = str(uuid4())
    db = pool()
    try:
        await db.execute(
            """insert into sessions(owner,level,id,updated_at) values
            ($1,1,$2,now()),($1,2,$2,now()),('other',1,$2,now()),($1,3,$2,now()-interval '31 days')""",
            owner,
            sid,
        )
        async with db.acquire() as conn, conn.transaction():
            await purge(conn)
            assert (
                await conn.fetchval("select count(*) from sessions where id=$1", sid)
                == 3
            )
        await delete_history(sid, User(owner, 1))
        rows = await db.fetch("select owner, level from sessions where id=$1", sid)
        assert set(map(tuple, rows)) == {(owner, 2), ("other", 1)}
    finally:
        await db.execute("delete from sessions where id=$1", sid)


@pytest.mark.asyncio
async def test_quota_fallback_discards_partial_output(monkeypatch):
    calls = []

    async def stream(first):
        yield Obj(choices=[Obj(delta=Obj(content="partial" if first else "answer"))])
        if first:
            raise litellm.RateLimitError("quota", llm_provider="test", model="first")

    async def provider(**kwargs):
        calls.append((kwargs["model"], kwargs["api_key"]))
        return stream(len(calls) == 1)

    monkeypatch.setenv("MORIO_API_KEY", "a")
    monkeypatch.setenv("MORIO_FALLBACK_MODEL", "second")
    monkeypatch.setenv("MORIO_FALLBACK_API_KEY", "b")
    monkeypatch.setattr(litellm, "acompletion", provider)
    assert await complete("first", [], stream=True) == "answer"
    assert calls == [("first", "a"), ("second", "b")]


@pytest.mark.asyncio
async def test_embedding_deadline_and_retry(monkeypatch):
    models = []

    async def provider(**kwargs):
        models.append(kwargs["model"])
        await asyncio.sleep(10)

    monkeypatch.setenv("MORIO_PROVIDER_TIMEOUT", "0.02")
    monkeypatch.setenv("MORIO_EMBED_MODEL", "fixed")
    monkeypatch.setenv("MORIO_FALLBACK_MODEL", "other")
    monkeypatch.setattr(litellm, "aembedding", provider)
    with pytest.raises(TimeoutError):
        await embed("test")
    assert models == ["fixed", "fixed"]


@pytest.mark.asyncio
async def test_unmigrated_schema_is_not_ready(monkeypatch):
    from morio.config import setting

    monkeypatch.setenv(
        "MORIO_DATABASE_URL", setting("DATABASE_URL") + "?search_path=pg_catalog"
    )
    async with (
        lifespan(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client,
    ):
        assert (await client.get("/health")).status_code == 200
        assert (await client.get("/ready")).status_code == 503
