# Morio - Secure Enterprise AI Assistant

The secure, permission-aware enterprise AI assistant.

## Local setup

Copy .env.example to .env. Generate independent hex values with `openssl rand -hex 32` for MORIO_JWT_SECRET and MORIO_DB_PASSWORD. Set `MORIO_API_KEY` to your Groq key and use the `groq/` prefix for both `MORIO_MODEL` and `MORIO_CHEAP_MODEL`.

Groq has no embeddings endpoint, so set `MORIO_EMBED_MODEL=gemini/gemini-embedding-001` and put the full Google AI Studio key (now prefixed `AQ.`) in `MORIO_EMBED_API_KEY`. Only omitting the variable reuses `MORIO_API_KEY`. A blank value stays blank. Rerun ingestion whenever the embedding model changes.

Run from the project root.

```sh
docker compose up --build -d
docker compose exec morio-api python -m morio.ingestion
curl localhost:8000/health
TOKEN=$(docker compose exec -T morio-api python -c 'import os,time,jwt; print(jwt.encode(dict(sub="alice",role="employee",iss="morio",aud="morio",exp=int(time.time())+900),os.environ["MORIO_JWT_SECRET"],algorithm="HS256"))')
curl -N localhost:8000/chat -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"question":"What is the annual leave?"}'
```

Wait for API startup before ingestion. The CLI defaults to docs/sample and accepts a complete replacement directory. Missing files are pruned. Markdown starts with e.g. `HR|1|v2` followed by headings and one fact per line. Rebuild when changing bundled files. Use a disposable deployment for tests and evals.

Pass the UUID from done as session_id for follow-ups. SSE carries sources, token fragments or tool_request, error on failure, and done. Try /my_actions for the count or /apply_leave tomorrow, /raise_it_ticket broken keyboard, /send_slack_message #team hello as question strings. Review the exact summary before confirming.

```sh
curl -X POST "localhost:8000/approvals/$ID" -H "Authorization: Bearer $TOKEN"
docker compose exec morio-api python -m pytest -q
docker compose exec morio-api ruff check --no-cache .
docker compose exec morio-api python -m evals.run_eval
```

Evals use live provider calls after sample ingestion and consume provider quota. Start with `python -m evals.run_eval --limit 4 --delay 4 --retries 3` for three answerable questions and one refusal, then remove `--limit 4` for the full suite. Each run uses a fresh subject to avoid cached responses. HTTP 429 and SSE rate limits trigger exponential backoff. The report separates rate events, exhausted cases and other errors. Errors contribute zero to every metric. All rates divide by the full case count. Correct refusals earn credit on negative cases across metrics, and refusal accuracy measures the answer-versus-refuse decision on both classes. Failed case IDs use one-based golden file line numbers. Missing metrics, exhausted retries, errors and failed thresholds cause a nonzero exit. Set `MORIO_INGEST_DELAY` in seconds to pace sample embeddings (default 0).

Threshold settings MORIO_MIN_RECALL, MORIO_MIN_MRR, MORIO_MIN_REFUSAL and MORIO_MIN_CITATION default to .85, .75, 1 and .8. Recall@5 and MRR use one expected file per answerable question. Refusal accuracy covers negative cases. Citation checks require the exact golden line and correct source number. This strict metric penalizes paraphrases. The separate faithfulness proxy (`MORIO_MIN_FAITHFULNESS`, default .8) requires the expected fact and its source citation, rejects extra numbers and checks for simple negations. It can miss unsupported extra claims or reject equivalent wording. It does not measure semantic entailment.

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

Employee 1, manager 2, HR 3 and exec 4 inherit lower clearances. HS256 is for development. Replace verify with issuer-bound OIDC verification for deployment. See docs/DECISIONS.md. Redis limits each subject to 60 authenticated requests per minute. Cache TTL is five minutes. MORIO_RERANK=1 enables word overlap. MORIO_CHEAP_MODEL and MORIO_MODEL default to gpt-4o-mini and gpt-4o. Morio requests 1536 dimensions and L2-normalizes document and query vectors. Request logs include generated IDs, latency, tokens and provider cost when available.

## Dependencies

FastAPI supplies validation and SSE via Starlette, Uvicorn serves ASGI, asyncpg runs SQL, redis provides async shared state, PyJWT verifies tokens, LiteLLM handles providers and pricing, opentelemetry-api supplies spans. pytest and pytest-asyncio run tests, Ruff checks code and HTTPX drives evals. Python 3.12 and Docker Compose are assumed.

## Limitations

HR, Jira and Slack are mock database writes only. No real delegation or delivery. Regex filters miss novel attacks and PII formats. Questions, document data and tool requests reach the configured provider. Session and audit data persist in plaintext. No retention job or approval expiry. Configure TLS, least-privilege database roles, secret management, encryption, provider controls and telemetry export before production. Compose uses the bootstrap DB owner. Connections are per request and vector search is exact. Load, concurrency, recovery and capacity for 10,000 employees remain unverified.

Run `scripts/e2e.sh` from a Python environment with the project dependencies and curl (7.82+). Export the same MORIO settings as the running API and optionally set `MORIO_E2E_URL` (default `http://localhost:8000`). Use a disposable database because sample ingestion prunes other documents. The script makes live provider calls and approves one mock leave request.

SSE tokens are provisional until the response completes successfully. Discard partial text on an `error` event (including `invalid_citation`) or an interrupted stream. Only validated answers and refusals are cached and saved to session history.
