# Deploy Morio on a dedicated host

This guide uses Docker Compose, Caddy, AWS Secrets Manager, a managed PostgreSQL 16 database with pgvector and a dedicated TLS Redis instance. The API runs on one host. Plan for downtime during upgrades. The production file is standalone. Never combine it with the development Compose files or copy a development checkout containing `.env` or `.history` onto a server.

## 1. Prepare infrastructure

- Use a clean release checkout, Docker Engine with Compose v2, and a DNS name pointing at the host. Permit inbound TCP 80 and 443 for Caddy. Restrict administrative access. Keep 8000, Postgres and Redis private. Allow outbound connections to the configured identity, AWS, model and alert services.
- Create a dedicated database with the vector extension available. Enable verified TLS, encrypted storage, automated backups and point-in-time recovery. Use a separate database per identity issuer. Provision an owner credential for migrations and ingestion only. Ensure the owner can install vector or arrange installation by the DBA first.
- As the administrator, provision a fresh non-owner login named `morio_api` with a password managed by the database or secret service. Give it CONNECT on the target database, no memberships, no special role attributes, no object ownership and no custom grants. Remove CREATE on the database and public schema from PUBLIC if present. Do not reuse this login across applications. The migration command grants access to the required tables. Every new API connection verifies its identity and TLS status.
- Provision dedicated non-clustered Redis with authentication, TLS, hostname verification, sufficient capacity and no eviction of rate limits or metrics. Use certificates trusted by the image for Redis and Postgres. For a private Postgres CA, mount its **public** root bundle read-only and set MORIO_PG_CA to the in-container path on both the release runner and API.
- Register an OIDC public browser client with authorization code flow and PKCE S256. Set the redirect URI to `https://YOUR_DOMAIN/` and allow that origin at the token endpoint. Issue RS256 access tokens with the exact issuer, a dedicated API audience, sub, exp and an administrator-controlled role of employee, manager, hr or exec. Use HTTPS for all identity endpoints.

## 2. Separate the two workload identities

Use an instance role on the host and an independent, short-lived release runner role. For EC2, require IMDSv2 and configure container access to instance credentials. Restrict untrusted workloads and metadata access. Verify that the production container can reach the workload identity service. Neither image needs AWS keys in files or environment variables.

Create two **JSON string** secrets in AWS Secrets Manager. Use the field names below exactly, without a MORIO_ prefix. Store values in the manager only. Do not pass credentials as CLI arguments. Grant each role `secretsmanager:GetSecretValue` only for its own secret and corresponding KMS decryption if necessary.

| Secret | Fields |
| --- | --- |
| Runtime | DATABASE_URL for morio_api, REDIS_URL, API_KEY, EMBED_API_KEY, ALERT_URL and optionally FALLBACK_API_KEY |
| Release | DATABASE_URL for the database owner and EMBED_API_KEY for ingestion |

Percent-encode credential components. Use a single hostname in each URL and omit query parameters. Database URLs take the form `postgresql://USER:PASSWORD@HOST:5432/DATABASE`. Redis requires `rediss://USER:PASSWORD@HOST:6379/0`. The runtime cannot use the migration credential. The application caches secret values in memory for the process lifetime. Recreate containers after rotation and verify readiness before invalidating the previous credential.

ALERT_URL must be an HTTPS endpoint accepting JSON POSTs with service, alerts and metrics fields. Use a dedicated webhook receiver that routes incidents to your on-call team. Responses must be 2xx. Test the receiver with synthetic data before go-live. Connector writes stay in mock mode.

## 3. Build one image

Build from the project root on the release runner. Use an immutable tag and distribute the same image to both machines through your private registry or trusted image transfer. Do not include the corpus or credentials in the build context.

```bash
export MORIO_IMAGE="morio-api:$(git rev-parse --short=12 HEAD)"
docker build -t "$MORIO_IMAGE" .
docker run --rm "$MORIO_IMAGE" python -m pip check
```

If using a registry, use the same fully qualified image reference on both machines and verify its digest. Do not deploy with uncommitted changes under a previous release's tag.

## 4. Migrate and ingest on the release runner

Export these non-secret settings on the release runner using its own workload identity. Replace all example identifiers and use the same embedding model on both hosts. Snapshot the database before upgrades. Stop writes during incompatible changes.

```bash
set -euo pipefail
export MORIO_ENV=production MORIO_AWS_REGION=us-east-1
export MORIO_SECRET_ID=morio/release
export MORIO_EMBED_MODEL=gemini/gemini-embedding-001
release_job() {
    docker run --rm -e MORIO_ENV -e MORIO_AWS_REGION -e MORIO_SECRET_ID \
      -e MORIO_EMBED_MODEL -e LITELLM_LOCAL_MODEL_COST_MAP=True "$@"
}
release_job "$MORIO_IMAGE" python -m morio.db
```

Ingestion **replaces the corpus** and removes absent documents. Verify the complete trusted Markdown directory, its clearance metadata and the operator's access to it before running the next command. Do not use the sample data on a production database.

```bash
export CORPUS=/absolute/path/to/approved-corpus
test -n "$(find "$CORPUS" -name '*.md' -print -quit)"
release_job --mount "type=bind,source=$CORPUS,target=/corpus,readonly" \
  "$MORIO_IMAGE" python -m morio.ingestion /corpus
```

## 5. Start on the runtime host

Use the release image from step 3. Export only non-secret identifiers and settings in your deployment environment. The model names are examples. Confirm provider access, data processing terms and cost limits. A fallback uses the primary API key unless you supply FALLBACK_API_KEY.

```bash
export MORIO_DOMAIN=assistant.example.org
export MORIO_SECRET_ID=morio/runtime MORIO_AWS_REGION=us-east-1
export MORIO_DAILY_BUDGET_USD=10
export MORIO_MODEL=groq/openai/gpt-oss-120b
export MORIO_CHEAP_MODEL=groq/openai/gpt-oss-20b
export MORIO_EMBED_MODEL=gemini/gemini-embedding-001
export MORIO_OIDC_ISSUER=https://id.example.org/realms/company
export MORIO_OIDC_AUDIENCE=morio-api MORIO_OIDC_CLIENT_ID=morio-web
export MORIO_OIDC_JWKS_URL="$MORIO_OIDC_ISSUER/protocol/openid-connect/certs"
export MORIO_OIDC_AUTHORIZE_URL="$MORIO_OIDC_ISSUER/protocol/openid-connect/auth"
export MORIO_OIDC_TOKEN_URL="$MORIO_OIDC_ISSUER/protocol/openid-connect/token"
: "${MORIO_IMAGE:?set the release image first}"
prod() { docker compose --env-file /dev/null -p morio-prod -f docker-compose.prod.yml "$@"; }
prod config --quiet
prod up -d --no-build --wait
prod ps
curl --retry 10 --retry-delay 3 -fsS "https://$MORIO_DOMAIN/ready"
```

The API binds only to loopback in Caddy's network namespace. Only the proxy publishes ports. Public traffic uses HTTPS. Leave MORIO_CORS_ORIGINS empty for the built-in same-origin UI. For another approved client, supply exact comma-separated HTTPS origins. The example daily budget is an alert threshold, not a spending cap.

## 6. Verify and maintain

1. Check HTTP redirects to HTTPS and the certificate matches the domain. Verify both /health and /ready externally. Confirm the root page signs in, a development token is refused and an employee cannot retrieve a known restricted document. Use synthetic data for these checks.
2. Verify the alert receiver and configure an independent external uptime check. The application cannot alert during total host failure. Monitor the daily cost estimate against actual provider billing. See [RUNBOOK.md](RUNBOOK.md).
3. Schedule `prod exec -T morio-api python -m morio.retention` daily from the deployment directory, with the same non-secret exports and prod function. Monitor exit status. Verify managed backups by restoring to an isolated instance before launch and periodically thereafter. Reapply deletions before serving restored data.
4. For rotation or a compatible release change, run `prod up -d --no-build --force-recreate --wait` and check readiness. On failure, stop traffic, revert MORIO_IMAGE to a compatible digest and restart. For incompatible migrations restore a fresh database, reconcile writes and update the managed connection URL first.
5. Run the GitHub checks and the manual live quality workflow against disposable sample services before promoting a release. Never use the production database for pytest, load tests or sample evaluations.
