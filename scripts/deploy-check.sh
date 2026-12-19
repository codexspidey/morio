#!/usr/bin/env bash
set -euo pipefail
export MORIO_DOMAIN=test.example.org MORIO_SECRET_ID=example MORIO_AWS_REGION=us-east-1 MORIO_DAILY_BUDGET_USD=5
export MORIO_MODEL=example MORIO_CHEAP_MODEL=example MORIO_EMBED_MODEL=example
export MORIO_OIDC_ISSUER=https://id.example.org MORIO_OIDC_AUDIENCE=api MORIO_OIDC_CLIENT_ID=web
export MORIO_OIDC_JWKS_URL=https://id.example.org/keys MORIO_OIDC_AUTHORIZE_URL=https://id.example.org/auth MORIO_OIDC_TOKEN_URL=https://id.example.org/token
docker compose --env-file /dev/null -f docker-compose.prod.yml config --format json | python -c '
import json,sys
services=json.load(sys.stdin)["services"]
assert set(services) == {"morio-api","proxy"}
app=services["morio-api"]
assert not app.get("ports") and app["network_mode"]=="service:proxy"
assert "127.0.0.1" in app["command"]
assert app["environment"]["MORIO_ENV"]=="production"
assert not set(app["environment"]) & {"MORIO_API_KEY","MORIO_DATABASE_URL","MORIO_REDIS_URL","MORIO_JWT_SECRET"}
assert {int(p["published"]) for p in services["proxy"]["ports"]}=={80,443}
'
