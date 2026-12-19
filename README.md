# Morio - Secure Enterprise AI Assistant

Morio answers policy questions using role-filtered documents and proposes actions for approval.

**[Try Morio in your browser](docs/USER_GUIDE.md)** covers sign-in, example questions, checking citations, practice approvals and a manual frontend checklist.

## Verification status

| Area | Evidence and limits |
| --- | --- |
| Local checks | Python 3.12 tests exercise migrated Postgres 16 with pgvector, Redis, both retrieval branches, session isolation, approvals, production token rejection, HTTP limits and shutdown. A disposable dump restored successfully with vector and text search checks. |
| Provider boundaries | Tests use locally signed JWTs and a supplied JWKS. They substitute model, embedding, HR, Jira and Slack calls. The separate evaluation and load runs used live Groq and Gemini calls. AWS Secrets Manager and alert delivery were tested with provider substitutes. No live identity provider or connector sandbox was verified in this pass. |
| Quality | The paced run completed 41/41 cases and passed all gates. Six live requests with two workers had zero errors and p95 of 2.81 s. A faster run hit quota limits. See [both reports](evals/results/2026-12-19.json) and [methodology](docs/DECISIONS.md). |
| Deployment | Local checks verified production Compose configuration, Postgres certificate rejection and database permissions. Gitleaks found no leaks in Git history and pip-audit found no known vulnerabilities in the resolved requirements. Public deployment, managed Redis TLS, hosted CI, scheduled backups and live notifications remain unverified. |

See the [deployment guide](docs/DEPLOYMENT.md) for setup and the [operations runbook](docs/RUNBOOK.md) for incident response, restore, deletion and regression procedures.

## Local setup

Copy .env.example to .env. Generate independent hex values with `openssl rand -hex 32` for MORIO_JWT_SECRET and MORIO_DB_PASSWORD. Set `MORIO_API_KEY` to your Groq key and use the `groq/` prefix for both `MORIO_MODEL` and `MORIO_CHEAP_MODEL`.

Groq has no embeddings endpoint, so set `MORIO_EMBED_MODEL=gemini/gemini-embedding-001` and put the full Google AI Studio key (now prefixed `AQ.`) in `MORIO_EMBED_API_KEY`. Only omitting the variable reuses `MORIO_API_KEY`. A blank value stays blank. Rerun ingestion whenever the embedding model changes.

### Python 3.12 development

Run from the project root. Use a shell-compatible .env with the generated hex password. The compose override publishes Postgres and Redis only on loopback.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
set -a
. ./.env
set +a
export MORIO_DATABASE_URL="postgresql://morio:${MORIO_DB_PASSWORD}@127.0.0.1:5432/morio"
export MORIO_REDIS_URL=redis://127.0.0.1:6379
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --wait morio-db morio-redis
python -m morio.db
python -m pytest
ruff check .
python -m morio.ingestion
uvicorn morio.main:app --no-access-log
```

Open http://localhost:8000/ and choose **Sign in**. In a second terminal at the project root, run `.venv/bin/python -m morio.dev_token`. Paste the printed token into the dialog. This development employee token lasts 15 minutes.

Pytest connects to the maintenance database postgres, creates morio_test if missing and runs numbered migrations automatically. Reserve Redis database 15 for tests. Set MORIO_TEST_DATABASE_URL and MORIO_TEST_REDIS_URL for dedicated test servers. Use simple URLs without query options and a local role able to create the database and vector extension. GitHub Actions performs the same checks with disposable services on pushes and pull requests.

### Localhost with Keycloak

On Linux with a systemd user session, complete the Python install and put the local Postgres URL including the password in .env. With port 8000 free, run `scripts/localhost.sh`. This starts the dev database and Redis, a loopback Keycloak container and the morio-local user service. The service creates morio_local, migrates it, ingests samples only when empty and reserves Redis database 14. Use http://localhost:8000 with username alice and the generated password in .history/localhost/password. Keep that directory private. The realm gives the demo client employee clearance. Its HTTP exception is restricted to the local issuer. Mock tools remain enabled.

Run the script again after reboot. Stop with `systemctl --user stop morio-local` and `docker compose -p morio-login -f docker-compose.local.yml down`. The database and Redis remain available for development.

### Docker setup

Development Compose runs `python -m morio.db` at startup. Browse to http://localhost:8000/ and choose **Sign in**. Use the token printed by the last command.

```sh
docker compose up --build -d
docker compose exec morio-api python -m morio.ingestion
curl localhost:8000/health
TOKEN=$(docker compose exec -T morio-api python -m morio.dev_token)
printf '%s\n' "$TOKEN"
```

To query the API directly in the same shell, use the token from the previous step.

```sh
curl -N localhost:8000/chat -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"question":"What is the annual leave?"}'
```

Wait for API startup before ingestion. The CLI defaults to docs/sample and accepts a complete replacement directory. Missing files are pruned. Markdown starts with e.g. `HR|1|v2` followed by headings and one fact per line. Rebuild when changing bundled files. Use a disposable deployment for tests and evals.

Pass the UUID from done as session_id for follow-ups. SSE carries sources, a validated token or tool_request, error on failure, and done. Try /my_actions for the count or /apply_leave tomorrow, /raise_it_ticket broken keyboard, /send_slack_message #team hello as question strings. Review the exact summary before confirming.

```sh
curl -X POST "localhost:8000/approvals/$ID" -H "Authorization: Bearer $TOKEN"
docker compose exec morio-api python -m pytest -q
docker compose exec morio-api ruff check --no-cache .
docker compose exec morio-api python -m evals.run_eval
```

Evals use live provider calls after sample ingestion and consume provider quota. Start with `python -m evals.run_eval --limit 4 --delay 4 --retries 3` for three answerable questions and one refusal, then remove `--limit 4` for the full suite. Each run uses a fresh subject to avoid cached responses. HTTP 429 and SSE rate limits trigger exponential backoff. The report separates rate events, exhausted cases and other errors. Errors contribute zero to every metric. All rates divide by the full case count. Correct refusals earn credit on negative cases across metrics, and refusal accuracy measures the answer-versus-refuse decision on both classes. Failed case IDs use one-based golden file line numbers. Missing metrics, exhausted retries, errors and failed thresholds cause a nonzero exit. Set `MORIO_INGEST_DELAY` in seconds to pace sample embeddings (default 0).

See [evaluation decisions](docs/DECISIONS.md) for thresholds. Recall@5 and MRR use the expected document. Citation precision measures how many cited passages identify the expected document or contain its fact. Citation recall checks coverage of the expected fact or source. Faithfulness separately checks the stated value against the cited evidence, including simple negation and number checks. It can miss unsupported extra claims or reject equivalent wording. It does not measure semantic entailment.

## Architecture

```mermaid
flowchart LR
  Client --> API[FastAPI + JWT]
  API --> Redis[Rate limit and exact cache]
  API --> Search[SQL clearance filter + RRF]
  Search --> PG[(Postgres + pgvector)]
  Search --> Model[LiteLLM]
  Model --> Verify[Citation checks and redaction]
  Verify --> Client
  API --> Tools[Registry and approvals]
  Tools --> PG
  API --> PG
```

Employee 1, manager 2, HR 3 and exec 4 inherit lower clearances. HS256 is for development. The standalone production stack requires OIDC. See docs/DECISIONS.md. Redis limits each subject to 60 authenticated requests per minute. Cache TTL is five minutes. MORIO_RERANK=1 enables word overlap. MORIO_CHEAP_MODEL and MORIO_MODEL default to gpt-4o-mini and gpt-4o. Morio requests 1536 dimensions and L2-normalizes document and query vectors. Request logs include generated IDs, latency, tokens and provider cost when available.

## Dependencies

FastAPI supplies validation and SSE via Starlette, Uvicorn serves ASGI, asyncpg runs SQL, redis provides async shared state, PyJWT verifies tokens, LiteLLM handles providers and pricing, opentelemetry-api supplies spans. pytest and pytest-asyncio run tests, Ruff checks code and HTTPX drives evals. Python 3.12 and Docker Compose are assumed.

## Limitations

Live actions use service credentials. There is no per-user provider delegation. Regex filters miss novel attacks and PII formats. Questions, document data and tool requests reach the configured provider. Session and audit data persist in plaintext. The operator must schedule the retention command. Approvals have no expiry. Development Compose uses a bootstrap DB owner and local .env. Production requires a restricted role, TLS data services and AWS Secrets Manager. Operators must configure encryption at rest, provider controls and telemetry access. The API uses a shared pool per worker and exact vector search. The small live probe does not establish sustained capacity or recovery time.

Run `scripts/e2e.sh` from a Python environment with the project dependencies and curl (7.82+). Export the same MORIO settings as the running API and optionally set `MORIO_E2E_URL` (default `http://localhost:8000`). Use a disposable database because sample ingestion prunes other documents. The script makes live provider calls and approves one mock leave request.

The API buffers provider output until citation validation and redaction finish. Invalid citations produce an error without answer tokens. The UI waits for done before rendering. Citation validation checks marker syntax and range and cannot guarantee truth.

## Evaluation and operations

Run `scripts/eval-isolated.sh` on Linux with Docker Compose, the project .venv and a configured shell-compatible .env for disposable sample ingestion and two reports under .history/eval-*/. The first covers the original 33 cases and the second covers cases 34 onward. Use `python -m evals.run_eval --start 34` against a running sample instance to run only the additions. Multi-source cases average retrieval credit over required documents and require each expected value beside its citation. Permission traps also check returned source paths. Review failed cases manually.

Set MORIO_LOAD_TOKEN to a short-lived bearer token and run `python -m morio.load --requests 40 --workers 8` against a disposable server. MORIO_LOAD_URL defaults to http://127.0.0.1:8000/chat. MORIO_LOAD_QUESTION defaults to an annual leave question and can consume provider quota. Each request appends a unique reference to avoid exact answer cache hits. The probe uses one subject and rejects slash commands. Run `scripts/eval-isolated.sh --full` for the paced 41-case run followed by a six-request probe with two workers. Set MORIO_OTLP_ENDPOINT to the full collector HTTP endpoint ending in /v1/traces to export batched spans. Protect the collector because exception details can be sensitive.

### Runtime controls

- `MORIO_ENV=production` requires OIDC and HTTPS identity endpoints. The default is development. Set `MORIO_CORS_ORIGINS` to exact comma-separated browser origins if needed. Cross-origin access is disabled by default. Bodies over 64 KiB get HTTP 413.
- `MORIO_DB_POOL_SIZE` defaults to ten connections per API worker. `/health` checks liveness. `/ready` checks the latest migration and Redis.
- `MORIO_PROVIDER_TIMEOUT` defaults to 25 seconds per attempt. Transient failures allow a second attempt. Configure `MORIO_FALLBACK_MODEL` and optionally `MORIO_FALLBACK_API_KEY` for chat and tool proposals. Approve the fallback provider for the same sensitive data first. Embeddings retry the same model. External writes have a 12-second deadline and no automatic replay.
- Pushes and pull requests run tests, a restore drill, pip-audit and Gitleaks. The **Live quality gates** workflow is manual because it consumes provider quota. In the GitHub evaluation environment, set variables MORIO_MODEL and MORIO_CHEAP_MODEL and secrets MORIO_API_KEY and MORIO_EMBED_API_KEY. It evaluates every case on disposable services and requires 1.00 for both refusal and source permissions.

## Deployment

Follow [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for infrastructure, IAM, migrations, corpus ingestion, HTTPS and verification. Use the standalone production Compose file. Keep the local development stack separate.

### Approved actions

MORIO_TOOL_MODE defaults to mock. Set it to live only with OIDC and provision the following for enabled workflows.

- MORIO_HR_LEAVE_URL must accept an HTTPS JSON POST with employee_id (OIDC sub) and request (free text), a bearer MORIO_HR_TOKEN and Idempotency-Key. A successful HTTP status means accepted.
- MORIO_JIRA_URL is the Jira Cloud site root. Configure MORIO_JIRA_EMAIL, MORIO_JIRA_TOKEN and MORIO_JIRA_PROJECT for Task creation.
- MORIO_SLACK_TOKEN is a bot token. Set MORIO_SLACK_CHANNEL to one allowed channel ID and use `/send_slack_message C123 hello` with that ID.

Every authenticated role can propose and approve its own actions. Limit service permissions accordingly. Review dispatching or uncertain audit records with the provider before manual recovery. A crash or timeout can leave an action delivered without local confirmation. Morio blocks repeat dispatch in these states.
