"""Print a short-lived employee token for the local development server."""

import time
from pathlib import Path

import jwt
from dotenv import load_dotenv

from morio.config import production, setting


def main() -> None:
    if not production():
        load_dotenv(Path(".env"))
    if production() or setting("AUTH_MODE", "dev") != "dev":
        raise SystemExit("Development tokens require development authentication.")
    secret = setting("JWT_SECRET")
    if len(secret) < 32:
        raise SystemExit("Set MORIO_JWT_SECRET to at least 32 characters in .env.")
    claims = {
        "sub": "alice",
        "role": "employee",
        "iss": "morio",
        "aud": "morio",
        "exp": int(time.time()) + 900,
    }
    print(jwt.encode(claims, secret, algorithm="HS256"))


if __name__ == "__main__":
    main()
