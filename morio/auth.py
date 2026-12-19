import asyncio
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from morio.config import production, setting

levels = {"employee": 1, "manager": 2, "hr": 3, "exec": 4}


@dataclass(frozen=True)
class User:
    id: str
    level: int


@lru_cache(maxsize=4)
def signing_keys(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, timeout=5)


def verify(token: str) -> User:
    mode = setting("AUTH_MODE", "dev")
    if production() and (mode != "oidc" or setting("LOCAL_OIDC") == "1"):
        raise HTTPException(503)
    if mode == "oidc":
        issuer, audience, url = (
            setting("OIDC_" + k) for k in ("ISSUER", "AUDIENCE", "JWKS_URL")
        )
        local = (
            setting("LOCAL_OIDC") == "1"
            and issuer == "http://localhost:18090/realms/morio"
            and url == issuer + "/protocol/openid-connect/certs"
        )
        if not audience or (
            not local
            and (not issuer.startswith("https://") or not url.startswith("https://"))
        ):
            raise HTTPException(503)
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") != "RS256" or not header.get("kid"):
                raise ValueError
            key = signing_keys(url).get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=issuer,
                audience=audience,
                options={"require": ["sub", "exp", "role"]},
            )
            if not claims["sub"]:
                raise ValueError
            return User(claims["sub"], levels[claims["role"]])
        except jwt.PyJWKClientConnectionError:
            raise HTTPException(503) from None
        except (jwt.PyJWTError, ValueError, TypeError, KeyError, OverflowError):
            raise HTTPException(401) from None
    if mode != "dev":
        raise HTTPException(503)
    key = setting("JWT_SECRET")
    if len(key) < 32:
        raise HTTPException(503)
    try:
        d = jwt.decode(
            token,
            key,
            algorithms=["HS256"],
            audience="morio",
            issuer="morio",
            options={"require": ["sub", "role", "exp"]},
        )
        if not d["sub"] or not isinstance(d["exp"], int):
            raise ValueError
        return User(d["sub"], levels[d["role"]])
    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError, OverflowError):
        raise HTTPException(401) from None


bearer = HTTPBearer()


async def identity(b: HTTPAuthorizationCredentials = Depends(bearer)) -> User:
    from morio.observe import limit

    user = await asyncio.to_thread(verify, b.credentials)
    await limit(user.id)
    return user


def validate_auth() -> None:
    if not production():
        return
    if (
        setting("AUTH_MODE") != "oidc"
        or setting("LOCAL_OIDC") == "1"
        or not setting("OIDC_AUDIENCE")
        or not setting("OIDC_CLIENT_ID")
    ):
        raise ValueError("Production requires OIDC")
    for key in ("ISSUER", "JWKS_URL", "AUTHORIZE_URL", "TOKEN_URL"):
        url = urlsplit(setting("OIDC_" + key))
        if url.scheme != "https" or not url.hostname or url.username is not None:
            raise ValueError("Production requires HTTPS OIDC endpoints")
