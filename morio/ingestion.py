import asyncio
import hashlib
import sys
from pathlib import Path

import asyncpg

from morio.config import setting
from morio.content import chunks
from morio.retrieval import embed, embedding_model


async def ingest(root: Path) -> None:
    if not root.is_dir():
        raise ValueError("Missing directory")
    c = await asyncpg.connect(setting("DATABASE_URL"))
    try:
        async with c.transaction():
            await c.execute("select pg_advisory_xact_lock(102)")
            seen = []
            for p in sorted(root.rglob("*.md")):
                if p.is_symlink():
                    raise ValueError("symlink")
                path = p.relative_to(root).as_posix()
                seen.append(path)
                text = p.read_text(encoding="utf8")
                digest = hashlib.sha256(
                    (embedding_model() + "|" + text).encode()
                ).hexdigest()
                if digest == await c.fetchval(
                    "select digest from documents where path=$1", path
                ):
                    continue
                meta, body = text.split("\n", 1)
                dept, level, version = meta.split("|")
                await c.execute("delete from documents where path=$1", path)
                await c.execute("insert into documents values($1,$2)", path, digest)
                for part in chunks(body):
                    await c.execute(
                        "insert into chunks(path,department,access_level,version,body,embedding) values($1,$2,$3,$4,$5,$6::text::vector)",
                        path,
                        dept,
                        int(level),
                        version,
                        part,
                        await embed(part),
                    )
            await c.execute(
                "delete from documents where not(path=any($1::text[]))", seen
            )
    finally:
        await c.close()


if __name__ == "__main__":
    asyncio.run(ingest(Path(sys.argv[1] if len(sys.argv) > 1 else "docs/sample")))
