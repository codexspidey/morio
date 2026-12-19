import asyncio
import ssl
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import asyncpg

from morio.config import production, setting


def connection_options() -> dict[str, object]:
    url = setting("DATABASE_URL")
    if not production():
        return {"dsn": url}
    target = urlsplit(url)
    if (
        target.scheme not in {"postgres", "postgresql"}
        or not target.hostname
        or not target.username
        or target.query
        or target.fragment
        or "," in target.hostname
    ):
        raise ValueError("Expected a single Postgres host with no query overrides")
    context = ssl.create_default_context(cafile=setting("PG_CA") or None)
    return {"dsn": url, "ssl": context, "timeout": 5}


async def grant_runtime(c: asyncpg.Connection) -> None:
    # The deployment administrator provisions this non-owner login separately.
    await c.execute("""
        REVOKE CREATE ON SCHEMA public FROM PUBLIC;
        REVOKE ALL ON ALL TABLES IN SCHEMA public FROM morio_api;
        GRANT USAGE ON SCHEMA public TO morio_api;
        GRANT SELECT ON migrations, chunks TO morio_api;
        GRANT SELECT, INSERT, UPDATE, DELETE ON sessions TO morio_api;
        GRANT SELECT, INSERT, UPDATE(status,approved) ON audit TO morio_api;
        GRANT SELECT, INSERT ON mock_actions TO morio_api;
    """)


async def verify_runtime(c: asyncpg.Connection) -> None:
    if not await c.fetchval("""
        SELECT current_user='morio_api' AND NOT rolsuper AND NOT rolcreaterole
        AND NOT rolcreatedb AND NOT rolreplication AND NOT rolbypassrls
        AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member=r.oid)
        AND NOT has_schema_privilege('public','CREATE')
        AND NOT has_database_privilege(current_database(),'CREATE')
        AND NOT has_table_privilege('chunks','INSERT,UPDATE,DELETE,TRUNCATE')
        AND NOT has_table_privilege('audit','UPDATE,DELETE,TRUNCATE')
        AND NOT has_table_privilege('migrations','INSERT,UPDATE,DELETE,TRUNCATE')
        AND EXISTS (SELECT FROM pg_stat_ssl WHERE pid=pg_backend_pid() AND ssl)
        FROM pg_roles r WHERE rolname=current_user
    """):
        raise RuntimeError("Unsafe production database role or transport")


async def migrate() -> None:
    c = await asyncpg.connect(**connection_options())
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
            if production():
                await grant_runtime(c)
    finally:
        await c.close()


_pool: asyncpg.Pool | None = None


def pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("Database pool is not running")
    return _pool


@asynccontextmanager
async def database() -> AsyncIterator[None]:
    global _pool
    db = await asyncpg.create_pool(
        **connection_options(),
        init=verify_runtime if production() else None,
        min_size=1,
        max_size=int(setting("DB_POOL_SIZE", "10")),
        command_timeout=10,
    )
    _pool = db
    try:
        yield
    finally:
        _pool = None
        try:
            await asyncio.wait_for(db.close(), 10)
        except TimeoutError:
            db.terminate()


if __name__ == "__main__":
    asyncio.run(migrate())
