# Morio operator runbook

Use the `prod` shell function in the [deployment guide](DEPLOYMENT.md) from the project directory on the intended host. Record incident times in UTC, the release, request IDs, impact and mitigation. Keep bearer tokens, questions, document bodies, tool arguments and secrets out of tickets and logs.

## Triage and recovery

1. Check `/health` and `/ready` over HTTPS, then `prod ps`. If liveness fails, inspect container exits and resource limits. If only readiness fails, check Postgres connectivity, the migrations table and Redis PING. Do not direct traffic to an unready instance. Apply pending migrations through the release step after backup.
2. Inspect restricted request logs. Count 5xx responses and `stream_error` together, since an SSE failure can have HTTP status 200. Track p95 latency, sum `quota_errors`, and aggregate `usd` per UTC day. Treat costs as estimates and reconcile against provider billing. The API samples Redis counters once a minute. Over the current and previous four minute buckets it alerts when more than 5% of responses fail or exceed 30 seconds, or when at least two quota errors occur. It alerts at 80% of the UTC daily budget and on metric store outages. Successful webhook sends suppress repeats for 15 minutes per process. Investigate alert_delivery_failed logs. Ingestion costs are outside these request counters. Configure an independent monitor for two consecutive readiness failures.
3. For quota exhaustion, pause load tests and ingestion. Check provider limits and the approved fallback. Never switch embedding models without rebuilding the complete corpus. For latency, check pool saturation and provider timings before increasing concurrency.
4. For exposure or authorization failures, stop traffic at the proxy, disable affected credentials at their issuer, preserve restricted evidence and notify the incident owner. Rotate affected secrets and verify that old tokens fail. Recheck access at every role before reopening.
5. For uncertain writes, disable live tools and reconcile each dispatching or uncertain audit UUID with provider records. Do not replay blindly. Record the evidence and require explicit human reconciliation before any replacement action.
6. Roll back to a known compatible image if needed. For incompatible schema changes, keep writes stopped and restore into a separate database. Verify readiness, an authorized query and a denied query before reopening. Record causes, remaining risk and a regression case.

## Backup and restore

For managed production Postgres, configure provider backups and point-in-time recovery. Restore a snapshot into an isolated private instance, apply the same access restrictions and compare migration names, counts, vector dimensions and clearance checks before cutover. Never attach the running API to a drill database.

For self-hosted development databases only, use the following Docker procedure. Schedule a daily dump and a pre-upgrade dump. Use an encrypted destination with restricted access. Copy off-host and verify integrity. The script produces a private, unencrypted custom-format archive. It excludes Redis, roles and secrets.

```sh
db_container=$(docker compose ps -q morio-db)
scripts/backup.sh "$db_container" morio morio /secure/morio-backups
```

For a drill, provision an isolated compatible pgvector container with the same database role. Set RESTORE_CONTAINER to its ID and ARCHIVE to the selected dump. Use a new database name each time and stop on any error.

```sh
set -e
docker exec "$RESTORE_CONTAINER" createdb -U morio morio_recovery
docker exec -i "$RESTORE_CONTAINER" pg_restore -U morio -d morio_recovery --exit-on-error --single-transaction < "$ARCHIVE"
docker exec "$RESTORE_CONTAINER" psql -U morio -d morio_recovery -c 'select name from migrations order by name' -c 'select access_level,count(*) from chunks group by access_level'
```

Compare counts and migration names with the source at backup time. Run the retention purge and reapply deletion requests since the backup before serving restored data. Reconcile audit state with external systems before enabling writes. Record restore duration and data loss window. CI also runs a disposable restore with a synthetic vector and full-text query after pytest.

## Chat retention and deletion

The default policy expires sessions after 30 days without a saved turn. Migration 007 starts this clock at migration time for existing rows. Reopening an expired session resets history and summary. Schedule `prod exec -T morio-api python -m morio.retention` daily to physically delete expired rows. Check exit status and deletion count. No scheduler is bundled.

Authenticated callers can issue `DELETE /sessions/{session_id}` to remove their history and summary at the current clearance. The endpoint returns 204 even when absent. New chat starts a new session without deleting the old one. Handle account-wide erasure separately across all clearances after identity verification. Keep a restricted deletion record outside the backup for restore reconciliation.

Cached answers expire within five minutes. Expire backup copies within 30 days. Audit records, mock actions and provider copies are outside session deletion and require separate retention controls. Confirm these defaults with the data owner before launch.

## Turn a wrong answer into a regression

1. Record the role, expected refusal or fact, document version and failure category. Replace private details with a synthetic example. Reproduce against disposable services.
2. Append a line to `evals/golden.jsonl` without renumbering older cases. Include question, role, path and expected value. Use a null path for a refusal and list forbidden source names for permission traps. Add a deterministic pytest for the underlying failure where possible.
3. Run `python -m evals.run_eval --start N --limit 1` with the new line number against the sample server. Capture the failing metric before fixing. Re-run the case, the entire suite and the live quality workflow. Review false positives manually and retain the report alongside the release. A quota failure is an incomplete measurement.
