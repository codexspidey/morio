import math

import asyncpg
import litellm

from morio.config import setting
from morio.observe import record

EMBED_DIMENSIONS = 1536


def embedding_model() -> str:
    return setting("EMBED_MODEL", "gemini/gemini-embedding-001")


async def embed(text: str) -> str:
    r = await litellm.aembedding(
        model=embedding_model(),
        input=[text],
        api_key=setting("EMBED_API_KEY", setting("API_KEY")),
        dimensions=EMBED_DIMENSIONS,
    )
    record(r)
    vector = r.data[0]["embedding"]
    if len(vector) != EMBED_DIMENSIONS:
        raise ValueError(
            f"Expected {EMBED_DIMENSIONS} embedding dimensions, got {len(vector)}"
        )
    norm = math.hypot(*vector)
    if not norm or not math.isfinite(norm):
        raise ValueError("Embedding must have a finite, nonzero L2 norm")
    return str([value / norm for value in vector])


RANKS = """
 WITH v AS (select id,row_number() over(order by embedding <=> $2::text::vector,id) r
 from chunks where access_level <= $1 order by r limit 30),
 k AS (select id,row_number() over(order by ts_rank(search,t) desc,id) r
 from chunks, plainto_tsquery('english',$3) t where access_level <= $1 and search @@ t order by r limit 30)
"""


async def retrieve(c: asyncpg.Connection, q: str, level: int) -> list[dict]:
    rows = await c.fetch(
        RANKS
        + """
 select path,body,department,version from (select * from v union all select * from k) ranks
 join chunks using(id) where access_level <= $1 group by chunks.id,path,body,department,version
 order by sum(1.0/(60+r)) desc,chunks.id limit 12
 """,
        level,
        await embed(q),
        q,
    )
    docs = [dict(row) for row in rows]
    if setting("RERANK") == "1":
        docs.sort(
            key=lambda d: len(set(q.lower().split()) & set(d["body"].lower().split())),
            reverse=True,
        )
    return docs[:5]
