#!/usr/bin/env bash
# Only for a fresh, disposable PostgreSQL CI container.
set -euo pipefail
pg=${1:?disposable PostgreSQL container}
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
openssl req -x509 -newkey rsa:2048 -sha256 -nodes -days 1 -subj '/CN=localhost' \
  -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1' \
  -keyout "$dir/server.key" -out "$dir/server.crt" 2>/dev/null
docker cp "$dir/server.key" "$pg:/tmp/test.key"
docker cp "$dir/server.crt" "$pg:/tmp/test.crt"
docker exec -u root "$pg" chown postgres:postgres /tmp/test.key /tmp/test.crt
docker exec -u root "$pg" chmod 600 /tmp/test.key
docker exec -i "$pg" psql -U postgres -v ON_ERROR_STOP=1 <<'SQL'
ALTER SYSTEM SET ssl_cert_file='/tmp/test.crt';
ALTER SYSTEM SET ssl_key_file='/tmp/test.key';
ALTER SYSTEM SET ssl=on;
SELECT pg_reload_conf();
SQL
export MORIO_TEST_CA="$dir/server.crt"
python -m pytest -q tests/test_production.py::test_tls_runtime
