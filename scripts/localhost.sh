#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
python -c 'from morio.local import realm; realm()'
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --wait morio-db morio-redis
docker compose -p morio-login -f docker-compose.local.yml up -d
if ! systemctl --user is-active --quiet morio-local.service; then
    systemd-run --user --unit=morio-local --working-directory="$PWD" \
        --property="EnvironmentFile=$PWD/.env" --setenv=LITELLM_LOCAL_MODEL_COST_MAP=True \
        "$PWD/.venv/bin/python" -m morio.local
fi
for _ in {1..120}; do
    if curl -fs http://localhost:8000/health >/dev/null &&
        curl -fs http://localhost:18090/realms/morio/.well-known/openid-configuration >/dev/null; then
        echo 'Open http://localhost:8000 and sign in as alice. Read the password from .history/localhost/password.'
        exit 0
    fi
    sleep 1
done
echo 'Check journalctl --user -u morio-local and docker compose -p morio-login -f docker-compose.local.yml logs' >&2
exit 1
