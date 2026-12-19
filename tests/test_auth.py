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


def test_oidc(monkeypatch):
    import json
    import time

    import jwt
    import pytest
    from cryptography.hazmat.primitives.asymmetric import rsa
    from fastapi import HTTPException

    from morio.auth import signing_keys, verify

    url = "https://example.org/keys"
    for key, value in {
        "AUTH_MODE": "oidc",
        "OIDC_ISSUER": "https://example.org",
        "OIDC_AUDIENCE": "api",
        "OIDC_JWKS_URL": url,
    }.items():
        monkeypatch.setenv("MORIO_" + key, value)
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    signing_keys(url).jwk_set_cache.put({"keys": [{**jwk, "kid": "one", "use": "sig"}]})
    claims = {
        "iss": "https://example.org",
        "aud": "api",
        "sub": "alice",
        "exp": int(time.time()) + 300,
        "role": "manager",
    }

    def encode(data: dict) -> str:
        return jwt.encode(data, private, algorithm="RS256", headers={"kid": "one"})

    assert verify(encode(claims)).level == 2
    for bad in [{"aud": "other"}, {"iss": "other"}, {"role": "admin"}, {"exp": 1}]:
        with pytest.raises(HTTPException):
            verify(encode(claims | bad))
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged = jwt.encode(claims, other, algorithm="RS256", headers={"kid": "one"})
    with pytest.raises(HTTPException) as exc:
        verify(forged)
    assert exc.value.status_code == 401
    signing_keys.cache_clear()


def test_production_blocks_development(monkeypatch):
    from morio.auth import HTTPException, validate_auth, verify

    key = secrets.token_hex(32)
    monkeypatch.setenv("MORIO_JWT_SECRET", key)
    token = jwt.encode(
        {
            "sub": "alice",
            "role": "exec",
            "iss": "morio",
            "aud": "morio",
            "exp": int(time.time()) + 60,
        },
        key,
    )
    assert verify(token).level == 4
    monkeypatch.setenv("MORIO_ENV", "production")
    with pytest.raises(ValueError):
        validate_auth()
    with pytest.raises(HTTPException):
        verify(token)
    monkeypatch.setenv("MORIO_AUTH_MODE", "oidc")
    monkeypatch.setenv("MORIO_LOCAL_OIDC", "0")
    for field in [
        "ISSUER",
        "JWKS_URL",
        "TOKEN_URL",
        "AUTHORIZE_URL",
        "CLIENT_ID",
        "AUDIENCE",
    ]:
        monkeypatch.setenv("MORIO_OIDC_" + field, "https://example.org")
    validate_auth()
    with pytest.raises(HTTPException) as exc:
        verify(token)
    assert exc.value.status_code == 401
    monkeypatch.setenv("MORIO_LOCAL_OIDC", "1")
    with pytest.raises(ValueError):
        validate_auth()
