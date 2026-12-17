import pytest

asyncpg = pytest.importorskip("asyncpg")


@pytest.mark.asyncio
async def test_permissions(monkeypatch):
    from morio import retrieval
    from morio.config import setting

    async def embedding(q):
        return str([1] * 1536)

    monkeypatch.setattr(retrieval, "embed", embedding)
    c = await asyncpg.connect(setting("DATABASE_URL"))
    try:
        await c.execute(
            "create temp table chunks (like public.chunks including defaults including generated)"
        )
        for n in [1, 4]:
            await c.execute(
                "insert into chunks(path,access_level,body,embedding) values($1,$2,'merger',$3::text::vector)",
                str(n),
                n,
                await embedding(""),
            )
        assert [d["path"] for d in await retrieval.retrieve(c, "merger", 1)] == ["1"]
        assert len(await retrieval.retrieve(c, "merger", 4)) == 2
    finally:
        await c.close()


@pytest.mark.asyncio
async def test_approval(monkeypatch):
    from morio.tools import propose, approve, User, litellm, HTTPException
    from morio.config import setting
    from types import SimpleNamespace as Obj
    from uuid import UUID, uuid4

    async def model(**kwargs):
        return Obj(choices=[Obj(message=Obj(content="apply_leave"))])

    monkeypatch.setattr(litellm, "acompletion", model)
    u = User(str(uuid4()), 1)
    c = await asyncpg.connect(setting("DATABASE_URL"))
    try:
        _, data = await propose(c, u, "/apply_leave tomorrow")
        key = UUID(data["id"])
        sql = "select count(*) from mock_actions where id=$1"
        with pytest.raises(HTTPException):
            await approve(key, User("other", 4))
        assert await c.fetchval(sql, key) == 0
        await approve(key, u)
        await approve(key, u)
        assert await c.fetchval(sql, key) == 1
    finally:
        await c.close()
