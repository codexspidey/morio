#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
out=".history/eval-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$out"
exec >"$out/run.log" 2>&1
source .venv/bin/activate
set -a
source .env
set +a
project="morio-eval-$(cat /proc/sys/kernel/random/uuid)"
cat >"$out/ports.yml" <<'YAML'
services:
  morio-db:
    ports: ["127.0.0.1::5432"]
  morio-redis:
    ports: ["127.0.0.1::6379"]
YAML
compose=(docker compose -p "$project" -f docker-compose.yml -f "$out/ports.yml")
cleanup() {
    if [[ -n "${server:-}" ]]; then kill "$server" || true; fi
    "${compose[@]}" down -v
}
trap cleanup EXIT
"${compose[@]}" up -d --wait morio-db morio-redis
db=$("${compose[@]}" port morio-db 5432)
cache=$("${compose[@]}" port morio-redis 6379)
export MORIO_DATABASE_URL="postgresql://morio:${MORIO_DB_PASSWORD}@${db}/morio"
export MORIO_REDIS_URL="redis://${cache}"
export MORIO_ENV=development MORIO_AUTH_MODE=dev MORIO_TOOL_MODE=mock MORIO_OTLP_ENDPOINT= LITELLM_LOCAL_MODEL_COST_MAP=True
export MORIO_JWT_SECRET="$(openssl rand -hex 32)"
python -m morio.db
if [[ "${1:-}" != --check ]]; then python -m morio.ingestion; fi
uvicorn morio.main:app --host 127.0.0.1 --port 0 --no-access-log >"$out/api.log" 2>&1 &
server=$!
for _ in {1..60}; do
    port=$(sed -n 's|.*running on http://127.0.0.1:\([0-9]*\).*|\1|p' "$out/api.log")
    if [[ -n "$port" ]]; then break; fi
    sleep 1
done
export MORIO_EVAL_URL="http://127.0.0.1:${port:?startup failed}/chat"
curl -fsS "http://127.0.0.1:$port/ready"
if [[ "${1:-}" == --check ]]; then exit 0; fi
status=0
if [[ "${1:-}" == --full ]]; then
    python -m evals.run_eval --delay 7 --retries 1 >"$out/full.json" || status=1
    export MORIO_LOAD_URL="$MORIO_EVAL_URL"
    MORIO_LOAD_TOKEN=$(python -c 'import jwt,time,os,uuid; print(jwt.encode(dict(sub=str(uuid.uuid4()), role="employee", exp=int(time.time())+900, aud="morio", iss="morio"),os.environ["MORIO_JWT_SECRET"]))')
    export MORIO_LOAD_TOKEN
    python -m morio.load --requests 6 --workers 2 >"$out/load.json" || status=1
    exit "$status"
fi
python -m evals.run_eval --limit 33 --delay 7 >"$out/baseline.json" || status=1
python -m evals.run_eval --start 34 --delay 7 >"$out/challenge.json" || status=1
exit "$status"
