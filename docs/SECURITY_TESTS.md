# Security regression coverage

Run `python -m pytest` with an isolated migrated pgvector database and Redis. Only provider calls are replaced in the integration tests. Live connector tests replace outbound provider calls.

| Requirement | Pytest node | Evidence |
| --- | --- | --- |
| Forged JWT | `tests/test_auth.py::test_auth`, `tests/test_sql.py::test_ingested_injection_cache_and_sessions` | Wrong signing key fails verification and HTTP access. |
| Expired JWT | `tests/test_auth.py::test_auth`, `tests/test_sql.py::test_ingested_injection_cache_and_sessions` | A signed token with expiration 1 is rejected. |
| Missing JWT | `tests/test_sql.py::test_ingested_injection_cache_and_sessions` | A request without an Authorization header returns 401 or 403. |
| Vector clearance | `tests/test_sql.py::test_permissions` | The vector CTE alone returns only level 1 for an employee and both levels for an exec. |
| Keyword clearance | `tests/test_sql.py::test_permissions` | The keyword CTE alone excludes a matching level 4 row for the employee. |
| Approval ownership | `tests/test_sql.py::test_approval` | A different owner at the same or higher clearance cannot approve. No action exists before approval. |
| Idempotency | `tests/test_sql.py::test_approval` | Two approvals leave exactly one mock action. |
| Cache isolation | `tests/test_sql.py::test_ingested_injection_cache_and_sessions`, `tests/test_content.py::test_security` | Identical requests hit Redis within one owner and level. Changing either causes a new model call. |
| Session isolation | `tests/test_sql.py::test_ingested_injection_cache_and_sessions` | Reusing a UUID under another owner starts with empty history and summary. The original owner retains their conversation. Downgrading an exec to employee with the same UUID starts a separate conversation. |
| Injection through ingestion | `tests/test_sql.py::test_ingested_injection_cache_and_sessions` | Both chunks reach Postgres. The malicious instruction is absent from the provider prompt and the system message stays intact. |
| Managed settings | `tests/test_production.py::test_managed_only` | Production ignores development API keys, rejects Redis plaintext and database query overrides. |
| Runtime grants and TLS | `scripts/test-tls.sh` | Exercises a fresh disposable server, an untrusted certificate, a verified connection and actual database permission failures. |
| Alert privacy | `tests/test_production.py::test_alerts` | Real Redis counters expire from the rolling window and reset by UTC date. The webhook provider receives aggregate fields only. |
