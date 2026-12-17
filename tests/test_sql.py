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
