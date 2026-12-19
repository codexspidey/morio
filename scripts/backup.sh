#!/usr/bin/env bash
# Usage: scripts/backup.sh CONTAINER DATABASE ROLE OUTPUT_DIRECTORY
set -euo pipefail
umask 077
container=${1:?container}
db=${2:?database}
role=${3:?role}
dir=${4:?output directory}
mkdir -p "$dir"
archive=$(mktemp "$dir/morio-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXXXX")
trap 'rm -f "$archive"' EXIT
docker exec "$container" pg_dump -U "$role" -Fc "$db" > "$archive"
docker exec -i "$container" pg_restore --list < "$archive" >/dev/null
mv "$archive" "$archive.dump"
echo "$archive.dump"
