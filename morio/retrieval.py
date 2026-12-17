import litellm
import asyncpg
from morio.config import setting


async def embed(text: str) -> str:
    r = await litellm.aembedding(
        model=setting("EMBED_MODEL", "text-embedding-3-small"),
        input=[text],
        api_key=setting("API_KEY"),
    )
    return str(r.data[0]["embedding"])


async def retrieve(c: asyncpg.Connection, q: str, level: int) -> list[dict]:
    return [
        dict(row)
        for row in await c.fetch(
            "select path,body,department,version from chunks where access_level <= $1 order by embedding <=> $2::text::vector limit 5",
            level,
            await embed(q),
        )
    ]
