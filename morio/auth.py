from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from morio.config import setting

levels = {"employee": 1, "manager": 2, "hr": 3, "exec": 4}


@dataclass(frozen=True)
class User:
    id: str
    level: int


def verify(token: str) -> User:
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

    user = verify(b.credentials)
    await limit(user.id)
    return user
