from morio.observe import record
import litellm
import asyncpg
from morio.config import setting


async def embed(text: str) -> str:
    r = await litellm.aembedding(
        model=setting("EMBED_MODEL", "text-embedding-3-small"),
        input=[text],
        api_key=setting("API_KEY"),
    )
    record(r)
    return str(r.data[0]["embedding"])


async def retrieve(c: asyncpg.Connection, q: str, level: int) -> list[dict]:
    rows = await c.fetch(
        """
 WITH v AS (select id,row_number() over(order by embedding <=> $2::text::vector,id) r
 from chunks where access_level <= $1 order by r limit 30),
 k AS (select id,row_number() over(order by ts_rank(search,t) desc,id) r
 from chunks, plainto_tsquery('english',$3) t where access_level <= $1 and search @@ t order by r limit 30)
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
