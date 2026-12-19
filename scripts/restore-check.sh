#!/usr/bin/env bash
# Run only on the disposable CI database after pytest.
set -euo pipefail
container=${1:?test container}
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
pg=(docker exec "$container")
sql() {
    "${pg[@]}" psql -U postgres -XAt -v ON_ERROR_STOP=1 -d "$1" -c "$2"
}
sql morio_test "insert into documents values('restore-canary','check');
insert into chunks(path,access_level,body,embedding)
values('restore-canary',4,'restore sentinel',array_fill(1::real,array[1536])::vector)"
archive=$(scripts/backup.sh "$container" morio_test postgres "$dir")
"${pg[@]}" createdb -U postgres morio_restore_test
docker exec -i "$container" pg_restore --exit-on-error --single-transaction -U postgres -d morio_restore_test < "$archive"
check="select count(*) from chunks where path='restore-canary' and access_level=4 and vector_dims(embedding)=1536 and search @@ plainto_tsquery('english','sentinel')"
[[ $(sql morio_restore_test "$check") == 1 ]]
[[ $(sql morio_restore_test 'select count(*) from migrations') == $(sql morio_test 'select count(*) from migrations') ]]
echo "Restore verified"
