import time
import secrets
import pytest

jwt = pytest.importorskip("jwt")


def test_auth(monkeypatch):
    from morio.auth import verify, HTTPException

    key = secrets.token_hex(32)
    monkeypatch.setenv("MORIO_JWT_SECRET", key)

    def token(role="employee", exp=int(time.time()) + 60, k=key):
        return jwt.encode(
            dict(sub="a", role=role, iss="morio", aud="morio", exp=exp),
            k,
            algorithm="HS256",
        )

    assert verify(token()).level == 1
    for t in ["unknown", token("admin"), token(exp=1), token(k=key + "x")]:
        with pytest.raises(HTTPException):
            verify(t)
