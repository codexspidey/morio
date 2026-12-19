import asyncio

import asyncpg

from morio.db import connection_options


async def purge(c: asyncpg.Connection) -> str:
    return await c.execute(
        "delete from sessions where updated_at <= now() - interval '30 days'"
    )


async def main() -> None:
    c = await asyncpg.connect(**connection_options())
    try:
        print(await purge(c))
    finally:
        await c.close()


if __name__ == "__main__":
    asyncio.run(main())
