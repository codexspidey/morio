import secrets
import time

import pytest

jwt = pytest.importorskip("jwt")


def test_auth(monkeypatch):
    from morio.auth import HTTPException, verify

    key = secrets.token_hex(32)
    monkeypatch.setenv("MORIO_JWT_SECRET", key)

    expiry = int(time.time()) + 60

    def token(role="employee", exp=expiry, k=key):
        return jwt.encode(
            {"sub": "a", "role": role, "iss": "morio", "aud": "morio", "exp": exp},
            k,
            algorithm="HS256",
        )

    assert verify(token()).level == 1
    for t in ["unknown", token("admin"), token(exp=1), token(k=key + "x")]:
        with pytest.raises(HTTPException):
            verify(t)
