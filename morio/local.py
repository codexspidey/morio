"""Bootstrap a loopback-only Keycloak demo and a separate sample database."""

import asyncio
import json
import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit

import asyncpg

from morio.config import setting
from morio.db import migrate

ROOT = Path(".history/localhost")
ORIGIN = "http://localhost:8000"
ISSUER = "http://localhost:18090/realms/morio"


def realm() -> None:
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = ROOT / "morio-realm.json"
    if path.exists():
        return
    password = secrets.token_urlsafe(24)
    with (ROOT / "password").open("x") as f:
        f.write(password + "\n")
    data = {
        "realm": "morio",
        "enabled": True,
        "sslRequired": "none",
        "registrationAllowed": False,
        "clients": [
            {
                "clientId": "morio-web",
                "publicClient": True,
                "standardFlowEnabled": True,
                "directAccessGrantsEnabled": False,
                "redirectUris": [ORIGIN + "/"],
                "webOrigins": [ORIGIN],
                "attributes": {"pkce.code.challenge.method": "S256"},
                "protocolMappers": [
                    {
                        "name": "api",
                        "protocol": "openid-connect",
                        "protocolMapper": "oidc-audience-mapper",
                        "config": {
                            "included.custom.audience": "morio-api",
                            "access.token.claim": "true",
                        },
                    },
                    {
                        "name": "employee",
                        "protocol": "openid-connect",
                        "protocolMapper": "oidc-hardcoded-claim-mapper",
                        "config": {
                            "claim.name": "role",
                            "claim.value": "employee",
                            "jsonType.label": "String",
                            "access.token.claim": "true",
                        },
                    },
                ],
            }
        ],
        "users": [
            {
                "username": "alice",
                "firstName": "Alice",
                "lastName": "Local",
                "email": "alice@example.org",
                "emailVerified": True,
                "enabled": True,
                "credentials": [
                    {"type": "password", "value": password, "temporary": False}
                ],
            }
        ],
    }
    path.write_text(json.dumps(data))
    path.chmod(0o644)


async def prepare() -> None:
    db = urlsplit(setting("DATABASE_URL"))
    if db.hostname not in {"localhost", "127.0.0.1"} or db.query:
        raise ValueError("Expected a local Postgres URL without query options")
    admin = await asyncpg.connect(db._replace(path="/postgres").geturl())
    try:
        if not await admin.fetchval(
            "select 1 from pg_database where datname='morio_local'"
        ):
            await admin.execute("create database morio_local")
    finally:
        await admin.close()
    endpoint = ISSUER + "/protocol/openid-connect/"
    config = {
        "DATABASE_URL": db._replace(path="/morio_local").geturl(),
        "REDIS_URL": "redis://127.0.0.1:6379/14",
        "AUTH_MODE": "oidc",
        "LOCAL_OIDC": "1",
        "TOOL_MODE": "mock",
        "OIDC_ISSUER": ISSUER,
        "OIDC_JWKS_URL": endpoint + "certs",
        "OIDC_AUDIENCE": "morio-api",
        "OIDC_CLIENT_ID": "morio-web",
        "OIDC_AUTHORIZE_URL": endpoint + "auth",
        "OIDC_TOKEN_URL": endpoint + "token",
    }
    os.environ.update({"MORIO_" + k: v for k, v in config.items()})
    await migrate()
    c = await asyncpg.connect(setting("DATABASE_URL"))
    try:
        empty = not await c.fetchval("select exists(select 1 from documents)")
    finally:
        await c.close()
    if empty:
        from morio.ingestion import ingest

        await ingest(Path("docs/sample"))


if __name__ == "__main__":
    realm()
    asyncio.run(prepare())
    os.execv(
        ".venv/bin/uvicorn",
        [
            "uvicorn",
            "morio.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
            "--no-access-log",
        ],
    )
