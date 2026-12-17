import asyncio
from pathlib import Path

import asyncpg

from morio.config import setting


async def migrate() -> None:
    c = await asyncpg.connect(setting("DATABASE_URL"))
    try:
        async with c.transaction():
            await c.execute("select pg_advisory_xact_lock(101)")
            await c.execute(
                "create table if not exists migrations(name text primary key)"
            )
            for p in sorted(Path("migrations").glob("*.sql")):
                if await c.fetchval(
                    "insert into migrations values($1) on conflict do nothing returning name",
                    p.name,
                ):
                    await c.execute(p.read_text())
    finally:
        await c.close()


if __name__ == "__main__":
    asyncio.run(migrate())
