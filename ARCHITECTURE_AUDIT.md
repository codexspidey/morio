# Morio architecture audit

**19 December 2026 · Working tree on `working` · Base `a28e3ce340f6056709b053a469dbff809902ace1`**

[Summary](#a-executive-summary) · [Layer scores](#b-master-feature-audit) · [Analysis](#c-layer-by-layer-analysis) · [Feature matrix](#d-feature-gap-matrix) · [Architecture](#e-execution-architecture) · [Verification](#verification-record) · [Scorecard](#f-production-readiness-scorecard) · [Roadmap](#g-prioritized-implementation-roadmap) · [Other capabilities](#h-additional-capabilities) · [Verdict](#i-final-architectural-verdict)

## A. Executive summary

**RAG-powered AI assistant · 32 of 60 maturity points (53.3%) · Hold unrestricted production use.** Morio has a working policy question and answer path, real database-backed access checks, browser login, and a separate approval workflow for explicit commands. An authenticated user selects each operation. The model can corroborate a command name. It has no interface to select or chain tools on its own.

The strongest evidence came from the running application. Both SQL retrieval branches filtered by clearance, a real local Keycloak login worked in Chromium, an interrupted client cancelled generation, and concurrent confirmation of one practice request produced one action. All 44 collected test cases passed across two runs. This audit used simulated model and outbound service responses. It establishes application behavior, without establishing live model accuracy, connector delivery or hosted availability. See [the verification record](#verification-record).

**What is complete for the stated scope.** The single-company, Markdown-based policy assistant described in `README.md:3–16` and `docs/DECISIONS.md:3–9` works through the browser with controlled providers. All 12 reference areas have some connected code. One layer meets the full core definition used here. Eleven have material limits against the broader reference. The feature count alone cannot predict release readiness. A restricted pilot with synthetic or approved documents, approved provider destinations and practice actions is the most defensible next environment.

### Findings that drive the decision

| Priority | Observed fact | Consequence and decision |
|---|---|---|
| P0 | After a sample policy moved from level 1 to 4, the employee's new results excluded it. The next prompt still included its old answer in history. `morio/main.py:140–175,196–207`, V12 | Retrieval correctly enforces current clearance. Historical answers have no reauthorization mechanism. Protect reclassified material across saved context before relying on revocation. This finding concerns the original subject. Cross-user tests passed. |
| P0 before sensitive use | The raw question, including a synthetic email, reached both provider interfaces and the next turn. Raw ingestion precedes redaction. The fallback can inherit the primary credential and receive identical context. `morio/retrieval.py:18–33`, `morio/providers.py:30–38`, V07, V12 | Explicitly authorize data and credentials for each destination. No actual credential disclosure or external transmission was demonstrated. |
| P0 before live writes | All signed-in roles may self-approve. Service credentials perform delivery. Dismiss leaves a pending row, which never expires. `morio/tools.py:60–142`, `morio/delivery.py:9–60`, V05, V15 | Keep practice mode until tool entitlements, final destinations, rejection, expiry and reconciliation are enforced. No unauthenticated or approval-free external write was observed. |
| P1 | A wrong value with an in-range citation and a length-truncated answer were both emitted as successes. `morio/content.py:40–55`, `morio/providers.py:58–65`, V09 | Syntactic provenance cannot assure policy accuracy. Check completion status and factual support before display, caching and persistence. |
| P1 | Two concurrent turns both ended successfully but saved just one pair. `morio/main.py:195–207,225`, V11 | A successful client response can overstate durability. Detect conflicts and acknowledge only committed turns. |
| P1 | Quality runs are manual. The two saved reports differ sharply under different pacing. `.github/workflows/quality.yml:1–9,26–50`, `evals/results/2026-12-19.json:2–38,131–155,201–208` | Require reproducible release evidence for the deployed routes and failure modes. A passing sample run gives little assurance about sustained traffic. |

### Boundary and method

* The audit covered **63 tracked files, including 24 with modifications, and 35 additional untracked files**. The SHA-256 of the sorted repository file checksum listing before this report was `59a85dd3d0e8b32ff9da22a40ad59171ec87d4c1686fab7a5fb9632cacee8cf0` (`git ls-files --cached --others --exclude-standard -z`, sorted with `sort -z`, then `xargs -0 sha256sum` and `sha256sum`). The untracked set includes `morio/providers.py`, `morio/http.py`, the browser, `migrations/006.sql` and `migrations/007.sql`, `tests/conftest.py`, both workflow definitions and production Compose. The base commit alone cannot reproduce this snapshot. A clean release must include its dependencies. No source, index, configuration or test was edited. Private `.env`, history data and user credentials were excluded.
* Inspection covered application and CLI entry points, imports and call sites, browser event handlers, SQL, all numbered migrations, sample policies, settings, packaging, deployment and maintenance scripts, test functions, eval data, saved results, workflows and documentation. Visual assets are presentation resources. A screenshot proves no behavior. No actionable TODO or FIXME surfaced. `morio/tools.py:17–25` is a Python protocol and `evals/run_eval.py:110–111` defines an exception. Neither placeholder body implements a runtime operation.
* **D** means documented or previously recorded. **S** means verified in this working tree by tracing code, including negative findings scoped to the enumerated entry points. **T** identifies an existing test executed here. **V** identifies an observed scenario in this audit. A label like T4 or V07 resolves to the exact test or procedure in the verification record. Runtime evidence applies only to the specified branch. External behavior stays **UNVERIFIED** where no live boundary was exercised.
* The intended product is a single-company policy assistant. The priority of an absent feature depends on that scope. Multi-tenancy, independent agents, semantic caching and incremental unvalidated text carry no automatic readiness penalty. The security review covers local implementation and controlled synthetic behavior. It makes no assertion about actual infrastructure, deployed secrets, provider retention or independent security certification.

## B. Master feature audit

Scores describe the layer as delivered. **0** absent, **1** scaffold, **2** basic with major limits, **3** functional MVP, **4** robust with relevant edge tests, **5** production-oriented with sufficient verification. Status assesses feature coverage. A strong implementation of a bounded subset can score well while leaving part of the broader reference open. Evidence identifiers in this table link to the analyses below and the verification record.

| Layer | Implementation Status | Maturity /5 | Implemented Features | Missing Features | Verification Status | Evidence |
|---|---|---:|---|---|---|---|
| 1. LLM integration | PARTIALLY IMPLEMENTED | 3 | Async LiteLLM, separate embedding settings, retry policy | Completion contract, credential binding, live qualification | S, T3/T6, V07/V09. Live unverified | `morio/providers.py:11–67`, `morio/retrieval.py:18–43` |
| 2. Prompts | PARTIALLY IMPLEMENTED | 2 | Grounding rules, dynamic JSON, separate proposal prompt | Managed versions, route-specific regression records | S, T4, V07/V08 | `morio/main.py:107–121,164–177`, `morio/tools.py:72–83` |
| 3. RAG | IMPLEMENTED | 3 | Full ingestion to cited response, SQL-filtered hybrid retrieval, replacement | Confidence gate, passage proof, scale validation | Real SQL and ingestion, simulated embeddings. T3/T4, V01–03/V12 | `morio/ingestion.py:21–58`, `morio/retrieval.py:46–74`, `morio/main.py:152–195` |
| 4. Streaming | PARTIALLY IMPLEMENTED | 2 | Native upstream stream request, SSE, safe buffering | Incremental UI, explicit cancellation, uniform errors | T4/T6, V07/V09/V10/V15 | `morio/providers.py:45–65`, `morio/static/chat.js:259–282` |
| 5. Memory | PARTIALLY IMPLEMENTED | 2 | Scoped session, last ten messages, extract, deletion | Conflict handling, source revocation, token budget | T2/T4/T6, V04/V11/V12/V15 | `morio/memory.py:4–19`, `morio/main.py:140–151,195–207` |
| 6. MCP and tools | PARTIALLY IMPLEMENTED | 2 | Four commands, registry, approval-bound adapters | Native tool calls, schemas, MCP, agent loop | T4/T5, V05/V08. Live delivery unverified | `morio/tools.py:28–142`, `morio/delivery.py:9–60` |
| 7. RBAC and OAuth | PARTIALLY IMPLEMENTED | 4 | PKCE, signed JWTs, SQL clearance, ownership, DB grants | Fine-grained scopes, delegated execution | Real local OIDC and DB TLS, T1/T4/T7, V03/V05/V15 | `morio/auth.py:12–109`, `morio/db.py:31–57`, `morio/static/signin.js:40–73` |
| 8. Approval | PARTIALLY IMPLEMENTED | 3 | Owner and level lock, immutable request inputs via API, claim before I/O | Expiry, rejection, complete destination binding | T4/T5, V05/V15 | `morio/tools.py:84–142`, `morio/static/chat.js:328–363` |
| 9. Guardrails | PARTIALLY IMPLEMENTED | 2 | Body limit, per-subject quota, regex filters, citation checks | Egress controls, secret detection, semantic checks | T2/T4/T6, V06/V09/V12/V13 | `morio/http.py:27–73`, `morio/guardrails.py:7–37`, `morio/content.py:31–55` |
| 10. Cache and routing | PARTIALLY IMPLEMENTED | 3 | Scoped exact Redis answers, word-count routing, estimated cost | Spend control, model capability checks, adaptive choice | T4/T7, V04/V07/V13 | `morio/main.py:178–195`, `morio/observe.py:47–55`, `morio/monitor.py:66–75` |
| 11. Reliability | PARTIALLY IMPLEMENTED | 3 | Attempt deadlines, selected transient retry, shared fallback context, write claim | Load shedding, jitter, provider health and recovery | T5/T6, V07/V08/V10. Live failover unverified | `morio/providers.py:11–67`, `morio/tools.py:109–142` |
| 12. Observability and evals | PARTIALLY IMPLEMENTED | 3 | Structured request logs, spans, alerts, 41 cases, manual gates | Correlation, route telemetry, enforced release gates | T6–T8, V14, D saved runs. Hosted runs unverified | `morio/observe.py:16–104`, `evals/run_eval.py:136–273`, `.github/workflows/quality.yml:1–50` |

## C. Layer-by-layer analysis

### 1. LLM API integration · 3/5

**S.** `morio/main.py:124–190` (`chat.stream`) owns orchestration. It calls `morio/providers.py:42–67` (`complete`) for answers. `morio/tools.py:60–83` (`propose`) uses the same adapter without streaming. `morio/retrieval.py:14–43` (`embedding_model`, `embed`) calls `litellm.aembedding` directly through `providers.attempt`. These are real SDK calls in application code. The browser receives public identity settings and its access token, with no model key in `morio/main.py:238–254` (`login_config`, `current_user`) or `morio/static/signin.js:14–73`.

| Path | Effective selection | Contract and limit |
|---|---|---|
| Short answer | `MORIO_CHEAP_MODEL`, default `gpt-4o-mini` | Under 12 whitespace-separated words. Streaming, usage requested, temperature 0, maximum 800 tokens. `morio/main.py:178–182`, `morio/providers.py:45–54` |
| Longer answer | `MORIO_MODEL`, default `gpt-4o` | Same answer options. No model capability negotiation. |
| WRITE confirmation | `MORIO_MODEL`, default `gpt-4o-mini` | Plain non-streaming text, no explicit output cap or temperature. Exact trimmed name match. `morio/tools.py:72–83` |
| All completion retries | Optional `MORIO_FALLBACK_MODEL`, otherwise repeat | One more attempt on selected errors. The fallback key defaults to the primary key. `morio/providers.py:11–38` |
| Ingestion and retrieval | `MORIO_EMBED_MODEL`, default `gemini/gemini-embedding-001` | Requests 1,536 dimensions, verifies finite nonzero norm and normalizes. Same-model retry only. `morio/retrieval.py:11–43` |

**D versus S.** `.env.example:6–11` suggests Groq Llama 3.3 70B and 3.1 8B plus Gemini. `docs/DEPLOYMENT.md:65–75` and `docs/DECISIONS.md:31–40` use Groq-hosted GPT-OSS 120B and 20B examples or historical runs. These differ from Python defaults. Model identifiers are passed to LiteLLM. There is no tested provider support catalogue. `morio/config.py:6–61` (`PROTECTED`, `managed_values`, `setting`) requires a named AWS secret for protected production settings with process-lifetime caching. `morio/main.py:34–40` checks nonempty keys. A missing embedding setting inherits the chat key. An explicitly empty development setting stays empty (T3). Closed-loop rotation and verifying provider destinations are operational tasks.

**Why 3.** This is a shared adapter with reusable policy, backed by SDK-call tests and fallback probes (T3/T6, V07–09). It trusts the first choice, message content, usage object and private cost metadata. Natural stream exhaustion counts as success regardless of finish reason. V09 received a length-limited partial sentence. The normal path writes its cache entry before emission. The probe did not read that particular entry back. Add a validated completion result, explicit provider and key mapping, and qualification tests before promoting a route.

### 2. System prompts · 2/5

**S.** `morio/main.py:107–121,164–177` (`SYSTEM`, `evidence`, `chat.stream`) defines a policy-answering role, no named model persona, evidence-only instructions, a `NONE` abstention convention, distrust of history and documents, and numbered references. One JSON user message contains normalized history, an extract, the raw question and ordered citation/text objects. Paths and versions are separately returned to the client. `morio/tools.py:72–83` embeds a second instructional string with a duplicate allowlist and passes the raw command. There is no prompt for READ, approval or direct guard refusal.

**Why 2.** System roles and dynamic context are integrated and primary/fallback requests match within each route (T2/T4, V07/V08). Prompts are hardcoded. Git is the only evident change history. No template identifier, deployment selector, prompt diff report, dedicated model-by-version tests or rollback mechanism was found. T4 compares the message to the current constant, so it cannot catch a bad edit to that constant. Extract the two contracts with explicit revisions and evaluate changes against answer, refusal, multi-turn and command cases. Prompt instructions do not enforce access control or truth.

### 3. Retrieval-augmented generation · 3/5

**S and runtime.** The full path is connected, including updates, authorization and client attribution (T2–T4, V01–04, V12, V15).

1. `morio/ingestion.py:14–64` (`embed_document`, `ingest`) takes a complete directory, locks ingestion with a transaction advisory lock, walks sorted Markdown files, rejects symlink files, reads UTF-8, and hashes model name plus file contents. It skips matching digests, parses `department|level|version`, deletes and rebuilds changed documents, embeds each chunk sequentially, then prunes absent files. Removing a document cascades to its chunks. An existing empty directory also represents an empty replacement. The nonempty check in `docs/DEPLOYMENT.md:56–63` is an operator step. No API upload, event listener or chunker-version digest was found.
2. `morio/content.py:8–20` (`chunks`) normalizes CRLF, splits at Markdown headings, repeats up to 200 heading characters, and slices bodies every 1,600 characters without overlap. No token or sentence boundary awareness. `migrations/001.sql:1`, `migrations/002.sql:1–2` and `migrations/003.sql:1–2` install vector, document digest and chunk metadata, clearance 1–4, a 1,536-dimensional vector, generated English text search and a GIN index. No vector index appears in migrations 001–007.
3. `morio/retrieval.py:46–74` (`RANKS`, `retrieve`) embeds the current question. Vector cosine distance and English `plainto_tsquery` with `ts_rank` each nominate up to 30. **Both branches and the fused join enforce `access_level <= $1`.** Reciprocal rank fusion sums `1/(60+rank)`, breaks ties by chunk ID and retains 12. `MORIO_RERANK=1` optionally sorts by distinct lowercased whitespace-token overlap. Only five return. No query rewriting, score cutoff, learned reranker or history-aware search. Department is provenance only.
4. `morio/main.py:152–177` excludes flagged bodies *after* top-five selection without backfilling. It role-redacts every returned string field, emits source path/version and gives the model numbered bodies. `morio/content.py:23–55` (`normalize_citations`, `citations`, `answer`) normalizes paired numeric markers, checks all brackets and index bounds and rejects missing or empty claims. The mixed-trust line check normally cannot run on a document already excluded upstream. `morio/static/chat.js:284–326` (`showAnswer`) displays cited file/version entries, without an original passage viewer.
5. With zero usable passages the app still invokes generation on a miss, then refuses. With weak passages, deciding ambiguity or relevance largely falls to the model. A citation need only be well formed and in range. V09 accepted a wrong value. `evals/run_eval.py:15–107` measures a sample-specific proxy offline, never on the serving path.

**Why 3.** Real Postgres, Redis, HTTP and browser tests establish integrated RAG. Synthetic vectors cannot establish ranking quality. Exact search, one large ingestion transaction including provider waits, no relevance gate and no persisted passage provenance constrain scale and revocation. Add versioned evidence, empty-corpus protection, calibrated abstention and representative measurements before changing the index.

### 4. Streaming · 2/5

**S.** `morio/providers.py:42–65` (`complete.call`) requests native asynchronous deltas and accumulates a fresh parts list per attempt. `morio/main.py:69–72,161–227` (`event`, `chat.stream`) sends SSE over POST. Source metadata can arrive early, followed by **one complete validated answer event**. Cached text, refusals and counts also fit in one event. No generated words are released while the provider runs. `morio/static/chat.js:259–282,390–427` (`api`, `readChat`, composer handler) waits for `response.text()`, stores one value per event name, requires `done` and rejects errors. Multiple token events would overwrite earlier ones. There is no WebSocket or simulated typing loop.

**Why 2.** T4 and V07/V10 demonstrate buffering, prefix isolation and disconnect handling on the tested Uvicorn stack. The UI offers a 150-second timeout. Its explicit AbortController at `morio/static/chat.js:149–174` covers token sign-in only. `morio/http.py:50–73` handles incoming disconnects and forwards subsequent receive calls. Response cancellation relies on Starlette. Invalid citations return an error without `done`, exhausted rate limits normally send both. Keep validation before publication. Add consistent terminal semantics, a stop control, explicit provider cleanup and safe progress events if needed. Incremental raw text would conflict with the current safety contract.

### 5. Memory and context · 2/5

**S.** `migrations/004.sql:1` and `migrations/007.sql:1–2` key plaintext history and summary by owner, numeric level and UUID with an indexed update time. `morio/main.py:64–66,140–151,164–175,195–207` creates a UUID as needed, resets rows idle for 30 days, validates history and injects it as JSON. `morio/memory.py:4–19` (`validate`, `roll`) accepts only user/assistant content records, retains ten messages and appends up to 120 characters per older message to a rolling 1,200-character tail. It is an extract, with no semantic summarization. There is no token-aware budgeting or relevant-memory search. Commands and early guard refusals never enter this history. Ordinary validated answers, cache hits and ordinary abstentions do.

`morio/main.py:97–104` (`delete_history`) deletes only the current subject, clearance and session. `morio/retention.py:8–23` (`purge`, `main`) physically deletes expired rows on invocation. `docs/RUNBOOK.md:36–42` requires separate scheduling and retention for other copies. `morio/static/chat.js:70–94,365–380,430–445` keeps the UUID in memory. A client retaining it can continue after reconnect. The UI loses it on reset, sign-out or reload. There is no session history list or cross-session profile.

**Why 2.** T2/T4/T6 and V04/V15 confirm isolation, follow-up context and deletion. No read API was found for arbitrary sessions. V11 demonstrates an unchecked optimistic update losing a turn. V12 demonstrates old evidence and raw user content surviving in context despite current retrieval filtering. Persist source references and a revision, revalidate prior context, bound input tokens and resolve concurrent commits explicitly.

### 6. MCP and agent tools · 2/5

**S.** `morio/main.py:128–139` sends a question beginning with `/` directly to `morio/tools.py:53–106` (`registry`, `propose`). Code partitions on the first space and selects an exact registry key. For a WRITE it requires nonblank text, rejects text that the role redactor would change, and asks the completion model to echo the selected name. A mismatch raises an error. The model supplies neither executable code nor new arguments. The server stores the original text. `Backend.run` is a protocol. The registry instantiates `MockBackend` for all four names. Live delivery branches separately through `approve` and `deliver`.

| Command | Class and purpose | Real operation in practice mode | Live operation and evidence |
|---|---|---|---|
| `/my_actions` | READ, count the caller's approvals | Writes a read audit row and counts the owner's `mock_actions` rows | Local count of owner's approved audit rows. No connector query, backend or level predicate. Prior practice approvals can contribute if the DB is reused. `morio/tools.py:37–42,84–102`. V05/V15 practice only |
| `/apply_leave` | WRITE, request time off | Approval inserts one local row by UUID | HTTPS HR POST with subject as employee ID and free-text request using a service bearer. `morio/delivery.py:9–14,51–58`. T4/T5, V05/V08/V15 |
| `/raise_it_ticket` | WRITE, create IT task | Same local write with the supplied description | Jira issue POST using service Basic auth, configured project, 200-character summary and owner-prefixed description. `morio/delivery.py:15–35,51–58`. T5 |
| `/send_slack_message` | WRITE, post channel message | Same local write. No actual channel validation in practice | Splits channel and message at delivery, verifies exact configured channel, disables markup and unfurls, checks HTTP success and response `ok`. `morio/delivery.py:36–60`. T5 |

All practice writes use `morio/tools.py:43–50,124–129`. T5 inserts synthetic live pending rows and substitutes outbound HTTP. **Real remote acceptance is unverified for all three.** `docker-compose.prod.yml:32–35` forces mock mode. Configuring credentials alone does not activate live delivery.

**Why 2.** There is genuine deterministic execution and a confirmation gate, with no MCP server/client, transport, handshake, tool listing, schema publication, provider `tools` definition, native function-call response processing, result reinjection, autonomous loop or multi-agent orchestration. The limit is structural, one command per chat. Unknown names surface as a generic SSE error. Add typed command contracts and authorization before considering any optional model-driven selection.

### 7. RBAC and OAuth · 4/5

**S and runtime.** `morio/static/signin.js:1–5,24–73` (`configuration`, `redirectToLogin`, `finishLogin`) implements authorization code with random state, PKCE S256, a temporary verifier and draft in session storage, callback cleanup, state comparison and a direct token exchange. The browser uses the access token in memory. `morio/static/chat.js:82–146,259–266` validates through `/me`, attaches bearer headers and signs out locally. No refresh, ID-token-based session, server logout or upstream revocation was found. V15 verified the local public client and real JWKS path using `morio/local.py:20–81` (`realm`), not hosted identity.

`morio/auth.py:12–109` (`levels`, `signing_keys`, `verify`, `identity`, `validate_auth`) uses HTTPBearer, thread-offloaded verification, RS256 with key ID, cached JWKS client, issuer, audience, subject, expiration and an allowed role. Development uses a minimum-length HS256 secret with fixed audience and issuer. Production validation rejects development auth and the specific local HTTP issuer exception. Invalid credentials typically yield 401, identity service failures can yield 503, and the subject limiter yields 429. Roles are employee 1, manager 2, HR 3 and exec 4, cumulatively. `MORIO_OIDC_SCOPE` affects login. No API permission scopes are checked.

| Enforcement boundary | Actual authority |
|---|---|
| API and service | `morio/main.py:60,97–104,124–125,248–254` and `morio/tools.py:109–123` depend on verified identity. Owner and level come from the token. UI busy flags, action hints and disabling invalid submissions are convenience only. |
| Retrieval and sessions | `morio/retrieval.py:46–65` filters all SQL paths. `morio/main.py:99–103,140–150,202–207` scopes all session operations. A UUID alone grants no access. |
| Database | `morio/db.py:13–57,89–98` checks production TLS and a restricted `morio_api` login, with column-limited audit updates. This shared login can read chunks, sessions and audit across users. No row-level policy in migrations. The application enforces per-user authorization. T7 tested actual SQL grant failures. |
| Tools | `morio/tools.py:63–71,94–102,111–135` requires OIDC mode for live writes and matching owner and level for approval. Counts are owner-wide. `morio/delivery.py:9–57` sends service credentials with some fixed routing. Provider-side privileges and per-user delegation are unverified and absent respectively. |
| Tenant | `docs/DECISIONS.md:3` and `docs/DEPLOYMENT.md:8–11` specify one company and a separate database per issuer. No tenant key in SQL or Redis. Do not share the deployment's stores across unrelated issuers. |

**Why 4.** The deployed-scope identity, ownership, clearance and transport checks have positive and negative runtime evidence (T1/T4/T7, V03–05/V13/V15). Broader enterprise RBAC is incomplete. Add per-tool and per-destination entitlement checks, verify the hosted identity configuration, and test changes in policy over a session. No backend depends solely on the UI to filter document clearance.

### 8. Human approval · 3/5

**S.** `migrations/005.sql:1–2` and `migrations/006.sql:1` store action UUID, owner, level, tool, raw arguments, status, creation and approval timestamps, backend and separate practice effects. `morio/tools.py:84–106` returns an ID and summary. `morio/static/chat.js:328–363` (`showProposal`) displays delivery mode and a text-only summary. Approve POSTs an empty object to the UUID endpoint. Dismiss removes the controls in the DOM. It sends no rejection.

`morio/tools.py:109–142` (`approve`) locks that owner's same-level row, returns 404 for absent or READ, returns prior success for approved, and rejects inconsistent states or backend changes with 409. It uses stored tool and arguments. Practice effect and approval commit together. Live dispatch requires OIDC mode, commits `dispatching` before external I/O, marks handled errors `uncertain` with 502, and marks reported success `approved`. An interruption, unhandled exception or final DB failure can leave `dispatching`. Replays cannot automatically resend either ambiguous state. `morio/delivery.py:51–60` sends an idempotency key. Downstream deduplication guarantees are unknown.

**Why 3.** T4/T5 and V05/V08/V15 establish effective server-side gating. A bearer-authorized POST constitutes consent. There is no independent evidence a human viewed the card, second approver, rejection endpoint, expiry, client intent deduplication, immutable transition log or provider receipt. Approval binds the stored command, arguments, level and backend. It does not snapshot the HR endpoint, Jira project or service identity. Repeated proposals generate different IDs. Add destination-bound, expiring decisions and auditable recovery. No execution path from model output directly to a sensitive write was found.

### 9. AI guardrails and security · 2/5

| Boundary | Programmatic enforcement | Residual exposure |
|---|---|---|
| HTTP | `morio/http.py:9–73` (`origins`, `HTTPPolicy`) validates configured origins, bounds actual request bytes at 65,536, replays the buffered body and sets no-store, frame, MIME, referrer, limited CSP and production HSTS headers. `morio/main.py:51–66` validates UUID and 1–4,000 characters. | The API permits whitespace-only questions. No total token estimate. CSP restricts framing, base and objects. It does not specify script sources. |
| Throttling | `morio/auth.py:88–93` calls `morio/observe.py:58–65` (`limit`) after token verification. Redis Lua increments a per-subject counter and sets a 60-second expiry on first use. Request 61 returned 429 in V13. | Public requests, failed verification and JWKS work precede authenticated quotas. No global in-flight or cost limit. |
| Instructions | `morio/guardrails.py:7–17` (`suspicious`, `guard`) matches selected English patterns. `morio/main.py:128–132,152–160` blocks matching questions and drops matching passages. `morio/content.py:40–55` checks generated text. | Novel, multilingual or context-dependent attacks and broad content moderation lack coverage. Unmatched instructions in history or documents rely on the model's behavior. Tool results never enter prompts. |
| Data | `morio/guardrails.py:20–28` (`redact`) masks selected email, pay, currency, long digit and identifier patterns for levels 1–2. `morio/main.py:158–160,190` applies it to documents and generated answers. `morio/tools.py:69–71` blocks recognized sensitive WRITE arguments at those levels. | Levels 3–4 intentionally pass through. Questions, earlier user text, unfiltered ingestion and some audit arguments remain raw. READ arguments are stored even though the UI rejects them. There is no general credential detector. The redactor is not an egress policy. |
| Output | `morio/content.py:23–55` checks citation syntax and range. `morio/static/chat.js:13–17,284–326,361` renders text nodes. The tool name must match exactly. | No entailment guarantee, structured answer schema or general safety policy. Cached answers skip fresh output validation. V09 demonstrates accepted incorrect text. |
| Operations | `morio/config.py:6–78`, `morio/db.py:13–57` and `morio/observe.py:68–104` separate production settings, check TLS and log selected metrics. | Plaintext application fields, service credentials and sensitive exception traces require restricted handling. Managed encryption, network controls and log/trace sinks are external. |

**Why 2.** T1/T2/T4/T6/T7 and V06/V12/V13 demonstrate useful deterministic checks. The largest gaps are prior-context authorization, controls over which provider receives which data, and missing output assurance. Improve those boundaries before expanding prompts or enabling external effects.

### 10. Caching and model routing · 3/5

**S.** `morio/main.py:164–195` selects by word count, then `morio/guardrails.py:31–37` (`cache_key`) hashes sorted JSON containing owner, level, chosen primary name, configured fallback name and complete messages. This covers the system text, question, history, summary and ordered redacted evidence text. The UUID, raw source paths, versions, actual serving model, guard policy revision and sampling settings are absent. Redis stores the final text for 300 seconds. Retrieval and embeddings still run on hits. The returned sources come from the current retrieval. Same-body metadata-only edits need not miss. A successful fallback can satisfy the next identical primary request.

V04 observed two completion calls and three embeddings for three requests across two owners. Another turn in the same session normally changes the key. There is no semantic lookup, embedding cache, provider prompt-cache control or explicit eviction on session deletion. Other caches serve different purposes, including the JWKS client, process secrets, Redis client, ingestion digest and eval corpus helpers (`morio/auth.py:21–23`, `morio/config.py:30–53`, `morio/observe.py:31–38`, `morio/ingestion.py:35–41`, `evals/run_eval.py:15–24,36–41`).

`morio/observe.py:47–55` (`record`) adds reported total tokens and an optional SDK cost estimate. `morio/monitor.py:33–75` (`aggregate`, `snapshot`, `incidents`) monitors daily totals and alerts at 80% of the configured budget. It cannot stop or downgrade a request. No speed, capability or price signal drives the route.

**Why 3.** Exact isolation and two named routes work (T2/T4/T7, V04/V07/V13). Policy versioning, actual-route attribution, usage completeness and admission control matter more here than semantic answer reuse. Measure hit rate, latency and cost by route before changing selection.

### 11. Reliability and fallback · 3/5

`morio/providers.py:11–39` (`attempt`) bounds each of at most two tries to a configurable 25 seconds by default, valid above zero through 120 seconds. A timeout, LiteLLM rate limit, connection, unavailable or internal server exception permits a second attempt after **fixed 250 ms**. SDK retries are set to zero at the call sites. Authentication errors, bad requests and validation failures have no alternate-route policy. There is no serving-path exponential backoff, jitter, retry-after logic, circuit breaker, provider health probe or overall request deadline. The exponential pause in `evals/run_eval.py:202–216` applies to the evaluator only.

| Branch | What is preserved | What can change or fail |
|---|---|---|
| Answer retry or fallback | `morio/main.py:152–194` constructs filtered evidence, the same system message, question, scoped history and summary once. `morio/providers.py:42–67` closes over the same messages and streaming options. The same citation and redaction checks run after either success. | Only selected model/key change intentionally. Authorization is not rerun mid-request. Each attempt gets a new buffer. No tool definitions on either route. No third attempt on malformed output. V07 compared arguments with nonempty history and five sources. |
| WRITE proposal retry or fallback | `morio/tools.py:63–93` uses the same literal prompt, command, argument check and exact returned-name comparison. It writes a pending record only after success. V08 compared messages. | Neither attempt has RAG, session history or native tools. Delivery still needs an authenticated separate POST. Non-streaming response assumptions can raise before a controlled error. |
| Embedding | `morio/retrieval.py:18–43` uses `chat=False`, retaining model, key and dimension. T6 verified the retry. | No cross-model embedding substitution or lexical-only degradation. If embedding fails, SQL and even a potential exact hit are unreachable. |
| Delivery | `morio/tools.py:124–142` and `morio/delivery.py:53–60` use a persisted claim, 10-second HTTP timeout and 12-second outer deadline. | No automatic external retry. Ambiguous success must be reconciled. The connector contract is independent of model failover. |

`morio/main.py:208–227` converts several provider and data exceptions to SSE errors, usually with HTTP 200 already sent. `IndexError`, `AttributeError`, unexpected shapes and some connection lifecycle failures are outside that list. `/ready` bounds DB and Redis checks to three seconds and tests only the latest migration name (`morio/main.py:75–94`). It does not check corpus presence, model service, IdP reachability or tool readiness. Redis failures in `identity` are outside `chat.stream`. No permission-relaxing fallback was found.

**Why 3.** T5/T6 and V07–V10 establish safe buffering and controlled failover in tested cases. Separate provider/credential approval, a bounded retry budget, overload behavior, durable reconciliation and an outage drill are needed for stronger reliability.

### 12. Observability and evaluations · 3/5

**Serving telemetry.** `morio/observe.py:16–28,41–104` (`tracer`, `record`, `Observe.__call__`) uses optional batched OTLP HTTP export, a request span, a context-local statistics dictionary and JSON logs on `morio.requests`. It generates a UUID, captures response status, total latency, stream error, quota errors, total tokens, estimated USD and cost completeness. It does not propagate an inbound trace context explicitly or return the UUID to clients. `morio/main.py:152,188` adds retrieval and prompt spans. `morio/tools.py:59,109` wraps proposal and approval. No per-attempt route, actual fallback success, cache hit, retrieval rank, guard decision, user-visible first-token latency or isolated delivery span is recorded.

`morio/monitor.py:21–105` validates the production alert URL and budget, aggregates five minute buckets and a UTC daily bucket in Redis, and polls every minute. Incident thresholds are over 5% error or over-30-second responses, at least two quota errors, or 80% of daily budget. Successful notices suppress repeats per process for 900 seconds. No bundled dashboard or external uptime monitor. `morio/main.py:34–48` starts and cancels one monitor per production lifespan. Health/readiness are excluded from aggregation. The denominator includes other public requests. Pricing is estimated. A stream without final usage leaves generation tokens unrecorded and can leave `cost_complete` true. Ingestion has no request context. Request logs omit prompt text by construction, with no global scrubber for dependency logs or span exceptions. `docker-compose.prod.yml:20–44` does not forward the optional OTLP endpoint.

**Software tests versus behavior.** T8 unit-tests the evaluator with constructed answers. `evals/run_eval.py:114–228` (`parse`, `run`) separately issues signed development HTTP requests to an actual server, parses SSE, counts errors and uses a fresh subject per run. `evals/golden.jsonl:1–41` contains 25 single-policy examples, eight initial negatives, two multi-source questions, two paraphrases, two near misses and two additional permission traps. There are 29 positives and 12 negatives. Under current routing only lines 34–35 reach the long-question route by word count. Line 33 normally stops at the input guard. No case explicitly forces fallback or evaluates tool use, multi-turn recall or cancellation.

`evals/run_eval.py:15–107,231–273` checks all returned paths against permissions, computes top-five recall, reciprocal ranks, citation precision/recall, refusal decisions and a lexical faithfulness proxy. Multi-source ranks average across required documents. A correct negative earns credit across metrics, so reported retrieval averages mix refusal and retrieval quality. Errors contribute zero to every metric. Defaults are 0.85 recall, 0.75 MRR and 1.00 elsewhere. Refusal and permission remain fixed at 1.00. Any exhausted case or failed aggregate threshold exits nonzero. V14 shows how a spurious extra claim can still score as faithful.

**D.** `evals/results/2026-12-19.json:2–138,139–208` records 28/41 completions, 13 exhausted rate limits and 6/6 load errors in one run. The paced run records 41/41, MRR 0.9878, other reported metric values 1.0 and zero errors in six load requests at two workers, p95 about 2.81 seconds. Cases 34–35 lost per-case rank credit. `docs/DECISIONS.md:31–40` supplies model attribution and methodology. The JSON lacks individual model routes, raw answers, build digest and prompt revision. These figures are historical, with no independent live reproduction here.

**CI and release.** `.github/workflows/check.yml:1–50` defines push/PR lint, pytest, TLS, Compose assertions, restore, history secret scanning and dependency auditing. `.github/workflows/quality.yml:1–50` is manually triggered, ingests samples, runs a dev-auth server and the whole live evaluator and uploads its JSON. It does not configure fallback. `docs/DEPLOYMENT.md:91–97` instructs operators to run it. Neither workflow connects a failing evaluation to an enforced deployment decision in this tree. Hosted settings remain unknown.

**Why 3.** Logs, Redis aggregation and the evaluator have meaningful tests. Export, alert routing and model quality require external qualification. Tie model and prompt provenance, sensitive-data-safe correlation and route-specific release evidence to promotion.

## D. Feature gap matrix

Each row classifies a distinct capability. The matching section in C names the enclosing function, execution path and limits. File references are repository-relative with inclusive line numbers. A reference without T or V is **static only** for the stated detail. T and V identify relevant checks, including tests of a related boundary when the listed capability is absent. For an absent feature the listed path is the integration point inspected. No passing test is inferred from absence. T and V references are indexed [below](#verification-record).

**IMPLEMENTED** means connected and functional in the stated scope. **PARTIALLY IMPLEMENTED** means substantial gaps remain. **SCAFFOLDED** marks disconnected supporting code. **BROKEN** requires observed incorrect operation. **NOT IMPLEMENTED** means no meaningful path was found. **UNVERIFIED** means verification stops short of a consequential external boundary. **NOT APPLICABLE** is reserved for out-of-scope behavior. Priorities apply to remaining work or regression protection. P0 blocks the indicated sensitive or live use, P1 is essential for production, P2 improves robustness, and P3 is optional. Rows for a working control can still call for high-priority preservation.

Across 184 rows, **67** are implemented, **65** partially implemented, **40** absent, **5** out of scope, **4** unverified, **2** broken and **1** scaffolded. The two broken behaviors are accepting a length-truncated completion and silently losing a concurrent turn. The other failed probes expose limits of partial controls or stronger policy expectations.

### D1. Model integration

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| Backend mediation | IMPLEMENTED | Browser calls FastAPI, server invokes SDK | Preserve server-only secrets | P1 | `morio/main.py:124–190`, `morio/providers.py:42–67` T4 V02 |
| Model settings | IMPLEMENTED | Two answering tiers and embedding identifier | Record effective versions | P2 | `morio/main.py:178–182`, `morio/retrieval.py:14–15` V13 |
| Provider abstraction | PARTIALLY IMPLEMENTED | Shared attempt policy, SDK-specific objects escape | Use one validated result type | P2 | `morio/providers.py:11–67`, `morio/observe.py:47–55` T6 |
| Live provider compatibility | UNVERIFIED | Model IDs and calls wired, historical reports only | Qualify deployed models and options | P1 | `.env.example:6–11`, `morio/providers.py:45–54` |
| Key lifecycle and binding | PARTIALLY IMPLEMENTED | Protected production allowlist, cached AWS response, fallback key reuse | Authorize each destination and verify rotation | P0 | `morio/config.py:6–61`, `morio/providers.py:36–37` T7 |
| Request shaping | IMPLEMENTED | System and user messages, answer parameters | Pin option compatibility | P2 | `morio/main.py:164–189`, `morio/providers.py:45–54` T4 V07 |
| Response shape | PARTIALLY IMPLEMENTED | Assumes first choice, text and usage attributes | Validate null, empty and malformed responses | P1 | `morio/providers.py:55–65`, `morio/observe.py:47–55` V09 |
| Truncation handling | BROKEN | Length-ended sentence with valid marker published | Check finish reason before success | P1 | `morio/providers.py:59–65`, `morio/main.py:189–195` V09 |
| Provider errors | PARTIALLY IMPLEMENTED | Named transient and HTTP/SSE handling | Define exhaustive boundary errors | P1 | `morio/providers.py:22–38`, `morio/main.py:208–225` T6 V07 |
| Production call path versus test doubles | IMPLEMENTED | Application calls SDK even in practice mode for WRITE | Keep substitutes in verification only | P2 | `morio/tools.py:69–83`, `morio/providers.py:52–54` T4 V08 |

### D2. System prompts

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| System-role injection | IMPLEMENTED | Fixed grounding string first | Preserve role and order | P1 | `morio/main.py:107–121,164–177` T4 |
| Identity and behavior | PARTIALLY IMPLEMENTED | Policy rules, Morio name in UI | Add persona only if needed | P3 | `morio/main.py:107–115`, `morio/static/chat.js:365–370` |
| Dynamic template | IMPLEMENTED | JSON history, summary, question and numbered documents | Validate serialized size | P2 | `morio/main.py:164–177` T2 T4 |
| Centralization | PARTIALLY IMPLEMENTED | One answer constant, separate tool literal | Centralize contracts and command list | P2 | `morio/main.py:107–115`, `morio/tools.py:72–83` |
| Prompt versions and selection | NOT IMPLEMENTED | Source edits only | Track revision and rollback mapping | P2 | `morio/main.py:107–115`, `morio/tools.py:72–83` |
| Prompt testing | PARTIALLY IMPLEMENTED | System equality, filtering and sample scoring | Gate revisions on behavior per route | P1 | `morio/main.py:164–177` T4 T8 |
| Within-route fallback consistency | IMPLEMENTED | Same messages reused for both attempts | Retest provider-specific formatting | P1 | `morio/providers.py:42–67` V07 V08 |
| Cross-path consistency | PARTIALLY IMPLEMENTED | WRITE has separate purpose and no evidence | Document intentional context differences | P2 | `morio/tools.py:72–83`, `morio/main.py:164–177` V08 |

### D3. Retrieval

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| Ingestion | IMPLEMENTED | Locked atomic Markdown replacement | Keep trusted publisher boundary | P1 | `morio/ingestion.py:21–64` T4 V01 |
| Parsing and preprocessing | IMPLEMENTED | UTF-8 header and normalized headings | Improve structural diagnostics | P2 | `morio/ingestion.py:29–44`, `morio/content.py:8–20` T2 V01 |
| Chunking | IMPLEMENTED | Heading plus fixed slices | Benchmark sentence and token boundaries | P2 | `morio/content.py:8–20` T2 |
| Embedding pipeline | IMPLEMENTED | Document and question share dimension and normalization | Track embedding revision per corpus | P1 | `morio/retrieval.py:11–43`, `morio/ingestion.py:14–18` T3 V01 |
| Vector storage | IMPLEMENTED | Postgres vector casts and cosine ordering | Measure large-corpus plans | P1 | `morio/retrieval.py:46–65` T4 V01 |
| Metadata | IMPLEMENTED | Path, department, version, level and digest | Persist chunk revision and identity in answer evidence | P2 | `morio/ingestion.py:35–54` V01 |
| Document access filtering | IMPLEMENTED | Trusted document level copied onto chunks, three SQL checks | Preserve checks in every branch | P0 | `morio/retrieval.py:46–65` T4 V03 |
| Department as ACL | NOT APPLICABLE | Provenance only under current policy | Require policy decision before changing | P3 | `morio/ingestion.py:42–52`, `morio/retrieval.py:60–65` |
| Top K | IMPLEMENTED | 30 per branch, 12 fused, 5 returned | Evaluate cutoffs and post-filter refill | P2 | `morio/retrieval.py:46–74` V07 |
| Hybrid retrieval | IMPLEMENTED | English lexical search plus vector reciprocal rank fusion | Benchmark against single branches | P2 | `morio/retrieval.py:46–65` T4 |
| Reranking | PARTIALLY IMPLEMENTED | Optional lexical overlap only, static inspection | Evaluate before enabling | P3 | `morio/retrieval.py:69–74` |
| Query rewriting | NOT IMPLEMENTED | Only current raw question sent to search | Test contextual rewrite if needed | P3 | `morio/main.py:152–157`, `morio/retrieval.py:64–67` |
| Evidence injection | IMPLEMENTED | Ordered body and marker in prompt | Retain stable source mapping | P1 | `morio/main.py:118–121,152–177` T2 T4 |
| Citations and attribution | PARTIALLY IMPLEMENTED | Syntax, bounds, path and version in UI | Add passage IDs and verify support | P1 | `morio/content.py:23–55`, `morio/static/chat.js:284–326` T2 V09 V15 |
| Insufficient context | PARTIALLY IMPLEMENTED | Refuses without usable markers, still generates on empty set | Short-circuit and calibrate weak evidence handling | P1 | `morio/content.py:40–55`, `morio/main.py:186–194` V01 V09 |
| Document updates | IMPLEMENTED | Model and text digest, transactional rebuild | Include parser revision | P1 | `morio/ingestion.py:35–55` V01 |
| Deletion and revocation | PARTIALLY IMPLEMENTED | Prune absent documents, cascade chunks, history survives | Invalidate stale context and guard empty replacements | P1 | `morio/ingestion.py:56–58`, `morio/main.py:164–175` V01 V12 |
| Retrieval evaluation | PARTIALLY IMPLEMENTED | Golden path recall and rank mixed with refusals | Add positive-only and multi-passage measures | P1 | `evals/run_eval.py:15–107` T8 V14 |

### D4. Streaming

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| Native provider interface | IMPLEMENTED | Streaming flag and delta iteration | Verify real provider disconnect and usage | P2 | `morio/providers.py:45–65` T4 T6 V10 |
| SSE transport | IMPLEMENTED | POST sources then answer or proposal and completion | Specify terminal event contract | P2 | `morio/main.py:69–72,161–227` V02 V10 |
| WebSocket transport | NOT APPLICABLE | SSE chosen for this one-way delivery | No second transport needed | P3 | `morio/main.py:227` |
| End-to-end streaming | PARTIALLY IMPLEMENTED | Browser receives response but reads it as a whole | Parse progress incrementally if useful | P2 | `morio/static/chat.js:268–282` V15 |
| Incremental answer rendering | NOT IMPLEMENTED | One validated answer, Map retains last token | Keep validation and design safe framing first | P3 | `morio/main.py:195`, `morio/static/chat.js:269–281` T4 |
| Explicit cancellation | NOT IMPLEMENTED | Chat timeout only | Expose cancel and test teardown | P2 | `morio/static/chat.js:259–266,390–427` |
| Client disconnect | IMPLEMENTED | ASGI cancellation observed during generation | Qualify reverse proxy and provider billing | P2 | `morio/http.py:50–73`, `morio/main.py:227` V10 |
| Stream errors | PARTIALLY IMPLEMENTED | UI rejects partial sequences, terminal events differ | Unify error and completion semantics | P1 | `morio/main.py:191–193,208–225`, `morio/static/chat.js:269–281` T4 V07 |
| Guarded fallback buffering | IMPLEMENTED | Per-attempt buffer, validate final result | Also reject incomplete final choices | P1 | `morio/providers.py:58–65`, `morio/main.py:189–195` T6 V07 |
| Safe delta helper | SCAFFOLDED | Unit-tested stable_prefix has no serving caller | Remove or qualify only if adopted | P3 | `morio/guardrails.py:40–52` T2 |

### D5. Memory

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| Persistence and session key | IMPLEMENTED | Postgres owner, clearance and UUID | Retain scoped predicates | P1 | `morio/main.py:140–151,202–207` T4 V04 |
| User and conversation isolation | IMPLEMENTED | Other subjects or levels start empty | Test issuer migration separately | P1 | `morio/main.py:140–151` T4 V04 |
| Short-term sliding window | IMPLEMENTED | Ten messages | Budget by model | P2 | `morio/memory.py:15–19` T2 |
| Summary | PARTIALLY IMPLEMENTED | Last 1,200 characters of cropped older messages | Retain evidence and context fidelity | P2 | `morio/memory.py:15–19` T2 |
| Cross-request resume | PARTIALLY IMPLEMENTED | Supplied UUID reuses the session, browser loses it on reset | Add scoped history UI only if required | P2 | `morio/static/chat.js:70–89,378,415` T4 V15 |
| Long-term cross-session profile | NOT IMPLEMENTED | No shared user facts | Define consent and retention before adding | P3 | `morio/main.py:140–175` |
| Memory relevance filtering | NOT IMPLEMENTED | All retained messages included | Measure relevance before expanding history | P3 | `morio/main.py:164–177` |
| Context window management | PARTIALLY IMPLEMENTED | Bounded characters, passages and output | Compute input and output token margin | P1 | `morio/memory.py:15–19`, `morio/providers.py:45–51` |
| Memory schema | IMPLEMENTED | Only user and assistant content entries | Validate stored summary and total size | P1 | `morio/memory.py:4–12` T2 |
| Concurrent turn durability | BROKEN | Two successes saved one exchange | Check revision and commit outcome | P1 | `morio/main.py:195–207` V11 |
| Historical access changes | PARTIALLY IMPLEMENTED | Level switches isolate, document reclassification leaves stored text | Version and reauthorize context | P0 | `morio/main.py:140–175` T4 V12 |
| Delete session | IMPLEMENTED | Current clearance and subject only | Extend erasure policy to other stores | P1 | `morio/main.py:97–104` T6 V15 |
| Retention | PARTIALLY IMPLEMENTED | 30-day lazy reset and purge CLI | Schedule, monitor and reconcile backups | P1 | `morio/main.py:141–145`, `morio/retention.py:8–23` T6 |

### D6. Tools and orchestration

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| MCP client | NOT IMPLEMENTED | No protocol session or client calls | Add only for required integrations | P3 | `morio/tools.py:17–65` |
| MCP server | NOT IMPLEMENTED | FastAPI exposes application routes | Define separate protocol surface only on demand | P3 | `morio/main.py:51–61,124–125` V13 |
| MCP transport and connection lifecycle | NOT IMPLEMENTED | Connector HTTP is direct delivery | Require authenticated sessions if adopted | P3 | `morio/delivery.py:51–60` |
| Dynamic discovery | NOT IMPLEMENTED | Static names only | Preserve explicit allowlisting if expanded | P3 | `morio/tools.py:53–65` |
| Registration and hardcoded invocation | IMPLEMENTED | Four command names with READ or WRITE | Avoid duplicating the list in UI and prompt | P2 | `morio/tools.py:53–83` V05 |
| Backend abstraction | PARTIALLY IMPLEMENTED | Protocol and mock implementation, separate live branches | Unify contracts for testing | P2 | `morio/tools.py:17–56,124–135` T5 |
| Typed tool schemas | NOT IMPLEMENTED | Free text after command | Define typed payloads and limits | P1 | `morio/tools.py:63–83`, `morio/delivery.py:9–50` |
| Native LLM function calling | NOT IMPLEMENTED | Text completion corroborates command name | Require validated schemas if introduced | P3 | `morio/providers.py:42–57`, `morio/tools.py:72–83` V08 |
| Argument validation | PARTIALLY IMPLEMENTED | Nonblank and redaction checks, late channel validation | Validate destination and business fields before proposal | P1 | `morio/tools.py:69–71`, `morio/delivery.py:36–39` T5 |
| READ execution | IMPLEMENTED | Real owner count plus audit | Clarify mode and clearance semantics | P2 | `morio/tools.py:37–42,94–102` V05 |
| Practice WRITE execution | IMPLEMENTED | Stored effect in transaction after approval | Retain no-network mode | P1 | `morio/tools.py:124–129` T4 V05 |
| Live WRITE delivery | UNVERIFIED | HR, Jira and Slack HTTP adapters tested at provider boundary | Verify remote receipts and privileges in sandboxes | P1 | `morio/delivery.py:9–60` T5 |
| Result reinjection | NOT IMPLEMENTED | Count or receipt returned directly to user | Require typed untrusted result handling if adopted | P3 | `morio/main.py:134–139`, `morio/tools.py:94–106` |
| Multi-step orchestration | NOT IMPLEMENTED | One command then separate approval | Design bounded state only for justified workflows | P3 | `morio/tools.py:60–142` V05 |
| Autonomous agent loop | NOT IMPLEMENTED | No planning or self-directed tool selection | Keep deterministic default | P3 | `morio/main.py:128–140` |
| Multi-agent delegation | NOT IMPLEMENTED | No agents, handoff or shared plan | No current requirement | P3 | `morio/main.py:124–227` |
| Execution limits and stopping | IMPLEMENTED | Single command, finite attempts, delivery deadline | Constrain any future chain explicitly | P2 | `morio/tools.py:63–106`, `morio/providers.py:18–39`, `morio/delivery.py:56–60` T6 |
| Tool failures | PARTIALLY IMPLEMENTED | Generic proposal errors, ambiguous delivery stops replay | Expose recoverable status and controlled error codes | P1 | `morio/main.py:208–225`, `morio/tools.py:130–142` T5 V05 |

### D7. Identity and authorization

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| Authentication middleware dependency | IMPLEMENTED | Bearer extraction and verified subject | Preserve negative cases | P1 | `morio/auth.py:85–93` T1 T4 |
| OAuth code flow and PKCE | IMPLEMENTED | State, S256 and code exchange in browser | Verify hosted client and redirect configuration | P1 | `morio/static/signin.js:40–73` V15 |
| OIDC access tokens | IMPLEMENTED | RS256, JWKS, issuer, audience, expiry, role and subject | Exercise key rollover and provider outages | P1 | `morio/auth.py:21–63` T1 V15 |
| Development JWT isolation | IMPLEMENTED | Separate HS256 mode, production blocks dev tokens | Retain production startup checks | P1 | `morio/auth.py:26–29,64–82,96–109` T1 V15 |
| Session lifecycle | PARTIALLY IMPLEMENTED | In-memory bearer and local sign-out | Specify revocation and refresh policy | P2 | `morio/static/chat.js:82–116,183–185` V15 |
| RBAC hierarchy | IMPLEMENTED | Four cumulative levels | Retest role mapping on identity changes | P1 | `morio/auth.py:12–18,49–59` T1 T4 |
| API permission scopes | NOT IMPLEMENTED | OIDC scope requested only at login | Check action permissions server-side | P1 | `morio/static/signin.js:45–49`, `morio/auth.py:49–59` |
| Protected API operations | IMPLEMENTED | Chat, approval, deletion and identity require bearer | Preserve dependency coverage | P1 | `morio/main.py:60,97–104,124–125,248–254` T4 V05 |
| Resource ownership | IMPLEMENTED | Explicit owner and level predicates for session and approval | Preserve on every transition | P0 | `morio/main.py:97–104,140–151`, `morio/tools.py:111–119` T4 T6 V05 |
| Retrieval authorization | IMPLEMENTED | Clearance inside vector, lexical and fused SQL | Retain branch-specific tests | P0 | `morio/retrieval.py:46–65` T4 |
| Database least privilege | PARTIALLY IMPLEMENTED | Separate runtime grants and TLS, broad read visibility | Verify deployed grants, consider additional row isolation | P1 | `morio/db.py:13–57` T7 |
| Tool-level authorization | PARTIALLY IMPLEMENTED | Same owner and level, live OIDC mode, fixed destinations | Grant specific operations and destinations before live use | P0 | `morio/tools.py:67–71,109–135` V05 |
| Provider-side user delegation | NOT IMPLEMENTED | Configured service identities only | Document least privilege or delegate as required | P2 | `morio/delivery.py:9–57` T5 |
| Shared tenant isolation | NOT APPLICABLE | One company per deployment by design | Keep databases and Redis namespaces separate | P3 | `morio/auth.py:15–18`, `morio/guardrails.py:31–37` |
| Unauthorized handling | IMPLEMENTED | Invalid JWT rejected, wrong owner hidden, restricted sources absent | Normalize outage and denial logging | P1 | `morio/auth.py:60–65`, `morio/tools.py:118–123` T1 T4 V03 V05 |
| Client and server validation parity | PARTIALLY IMPLEMENTED | Menu checks READ arguments, server accepts unused text | Enforce command shape in service | P2 | `morio/static/chat.js:395–401`, `morio/tools.py:63–102` |

### D8. Human decisions

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| Operation classification | IMPLEMENTED | One READ and three WRITEs | Make policy explicit for additions | P1 | `morio/tools.py:53–56` T4 |
| Side-effect gate | IMPLEMENTED | WRITE proposal persists pending only | Preserve before all effects | P0 | `morio/tools.py:84–106,109–135` T4 V05 |
| Confirmation interface | IMPLEMENTED | Text summary, mode, Approve and Dismiss | Show resolved destination and expiry | P1 | `morio/static/chat.js:328–363` V15 |
| Persistent pending state | IMPLEMENTED | UUID, creator, level, tool, arguments and backend | Add policy version and decision details | P1 | `morio/tools.py:84–105` V05 |
| Server-side approval | IMPLEMENTED | Authenticated row lock and status check | Re-evaluate action entitlement | P0 | `morio/tools.py:109–135` T4 V05 |
| Exact action binding | PARTIALLY IMPLEMENTED | Server uses stored arguments, destination configuration can change | Snapshot approved target and canonical payload | P0 | `morio/tools.py:111–135`, `morio/delivery.py:11–41` T5 |
| Rejection workflow | NOT IMPLEMENTED | Dismiss changes the UI only | Persist final rejection and deny later approval | P1 | `morio/static/chat.js:355–359` V15 |
| Expiry | NOT IMPLEMENTED | Creation timestamp unused for eligibility | Enforce server-side maximum age | P1 | `morio/tools.py:111–124` |
| Duplicate approval prevention | IMPLEMENTED | Lock, approved replay, claim before dispatch | Verify crash scenarios | P1 | `morio/tools.py:111–142` T4 T5 V05 |
| Duplicate proposal prevention | NOT IMPLEMENTED | Fresh UUID per submission | Add scoped client intent key | P2 | `morio/tools.py:63–66,84–93` |
| Approval audit trail | PARTIALLY IMPLEMENTED | Mutable current status and approval time | Append decisions and redacted receipts | P1 | `morio/tools.py:84–93,124–141` T5 V15 |
| Bypass prevention and recovery | PARTIALLY IMPLEMENTED | No model write path, bearer POST is sufficient, uncertain blocks retry | Require stronger confirmation where risk warrants and reconcile | P1 | `morio/tools.py:109–142` T4 T5 V08 |

### D9. Guardrails and security

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| Direct prompt injection | PARTIALLY IMPLEMENTED | English pattern gate on question | Expand adversarial coverage and containment | P1 | `morio/guardrails.py:7–17`, `morio/main.py:128–132` T2 V06 |
| Jailbreak detection | PARTIALLY IMPLEMENTED | Selected literal patterns | Benchmark paraphrases and false positives | P1 | `morio/guardrails.py:7–17` T2 |
| Indirect document injection | PARTIALLY IMPLEMENTED | Flagged chunks removed before prompt | Cover mixed and multilingual content and prior context | P1 | `morio/main.py:152–160` T4 |
| Indirect tool-result instructions | NOT APPLICABLE | Tool outputs never enter the model | Treat as untrusted if introduced | P3 | `morio/main.py:134–139`, `morio/tools.py:94–106` |
| Input validation and sanitization | PARTIALLY IMPLEMENTED | UUID, character checks and JSON construction | Reject empty normalized text and validate typed commands | P2 | `morio/main.py:64–66,164–177` |
| Broad malicious content classification | NOT IMPLEMENTED | Only injection-related patterns | Define policy-specific categories if needed | P2 | `morio/guardrails.py:7–17` |
| Request size | IMPLEMENTED | 64 KiB actual body and 4,000 characters | Preserve chunked request tests | P1 | `morio/http.py:50–73`, `morio/main.py:64–66` T6 |
| Token limits | PARTIALLY IMPLEMENTED | 800 for streamed completion only | Add budget for input and proposal result | P1 | `morio/providers.py:44–54` |
| Subject rate limiting | IMPLEMENTED | Atomic fixed-window counter | Monitor capacity and 429 outcomes | P1 | `morio/observe.py:58–65` V13 |
| Unauthenticated load control | NOT IMPLEMENTED | Verification before limiter | Limit at ingress and cap concurrency | P1 | `morio/auth.py:88–93`, `docker-compose.prod.yml:3–13` |
| Provider data minimization | PARTIALLY IMPLEMENTED | Question, ingestion and stored context can be raw | Approve destinations and minimize by classification | P0 | `morio/ingestion.py:46–55`, `morio/main.py:164–175`, `morio/retrieval.py:18–33` V12 |
| PII detection and masking | PARTIALLY IMPLEMENTED | Role-dependent patterns on evidence and output | Test coverage by data class | P1 | `morio/guardrails.py:20–28`, `morio/main.py:158–160,190` T2 V07 |
| General secret detection | NOT IMPLEMENTED | No dedicated secret policy for generated or submitted text | Add scoped secret controls | P1 | `morio/guardrails.py:20–28`, `morio/main.py:189–195` |
| Sensitive information filtering | PARTIALLY IMPLEMENTED | Clearance SQL plus role-based redaction | Reassess stale memory and provider scope | P1 | `morio/retrieval.py:46–65`, `morio/main.py:164–175` T4 V12 |
| Output structure | PARTIALLY IMPLEMENTED | Marker parser and exact proposal-name comparison | Validate completion shape and claims | P1 | `morio/content.py:23–55`, `morio/tools.py:72–83` T2 V09 |
| Unsafe output filtering | PARTIALLY IMPLEMENTED | Pattern rejection before token event | Define coverage beyond instruction patterns | P1 | `morio/content.py:40–47`, `morio/main.py:190–195` |
| Safe UI rendering | IMPLEMENTED | Text nodes for content, controlled citation buttons | Extend browser regression checks | P1 | `morio/static/chat.js:13–17,284–326,361` V15 |
| Execution restrictions | PARTIALLY IMPLEMENTED | Allowlist, original arguments, HTTPS and one channel | Validate tool-specific destinations and grants | P1 | `morio/tools.py:53–83`, `morio/delivery.py:36–57` T5 |
| Excessive agency prevention | IMPLEMENTED | No model-selected tools or automatic WRITE | Keep explicit review | P1 | `morio/tools.py:60–106` V08 |
| Cross-user isolation | IMPLEMENTED | Owner-scoped SQL, role-aware exact key | Keep negative tests on all new paths | P0 | `morio/guardrails.py:31–37`, `morio/main.py:140–151` T4 V04 |
| Infrastructure and secret management | PARTIALLY IMPLEMENTED | AWS loader, TLS checks, restricted container | Prove rotation, managed transport and storage policies | P1 | `morio/config.py:30–78`, `morio/db.py:13–57`, `docker-compose.prod.yml:12–34` T7 |
| Security logging | PARTIALLY IMPLEMENTED | Status and action state, no structured guard reason | Log safe denials, policy IDs and decisions | P1 | `morio/observe.py:68–104`, `morio/tools.py:84–93` T6 |

### D10. Cache and model selection

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| Exact response cache | IMPLEMENTED | Redis stores validated or refused text | Track actual serving route and hit rates | P2 | `morio/main.py:183–195` T4 V04 |
| Cache storage and TTL | IMPLEMENTED | Decoded Redis values expire in 300 seconds | Measure evictions and capacity | P2 | `morio/observe.py:31–38`, `morio/main.py:186–194` V04 |
| Invalidation | PARTIALLY IMPLEMENTED | Fresh retrieval and message hash, no policy version or explicit delete eviction | Version validation policy and define erasure | P1 | `morio/main.py:97–104,152–194` V04 V12 |
| Identity and clearance-aware cache | IMPLEMENTED | Owner, level, models and full messages in digest | Maintain isolation tests | P0 | `morio/guardrails.py:31–37`, `morio/main.py:183–185` T2 T4 V04 |
| Semantic answer caching | NOT IMPLEMENTED | No vector lookup for previous answers | Consider only with permission and evidence equivalence | P3 | `morio/main.py:183–195` |
| Cache similarity thresholds | NOT APPLICABLE | Exact digest comparison only | Calibrate if semantic reuse is introduced | P3 | `morio/guardrails.py:31–37` |
| Explicit provider prompt caching | NOT IMPLEMENTED | No cache directives in requests | Verify vendor behavior separately | P3 | `morio/providers.py:44–54` |
| Rule-based routing | IMPLEMENTED | Under 12 words selects cheaper route | Measure quality and cost split | P2 | `morio/main.py:178–182` V07 V13 |
| Query complexity | PARTIALLY IMPLEMENTED | Word count as sole proxy | Validate on representative queries | P2 | `morio/main.py:178–182` V13 |
| Cost-based routing | NOT IMPLEMENTED | Prices recorded after choice | Use validated price limits where required | P2 | `morio/main.py:178–182`, `morio/observe.py:47–55` |
| Latency-aware routing | NOT IMPLEMENTED | No health or speed signal | Use measured route health if needed | P2 | `morio/main.py:178–182` |
| Capability-aware routing | NOT IMPLEMENTED | Same options sent to any named answer model | Reject incompatible destinations | P1 | `morio/providers.py:42–54` V07 |
| Token consumption | PARTIALLY IMPLEMENTED | Accumulates available provider usage | Account for missing usage and failed attempts | P1 | `morio/observe.py:47–55`, `morio/providers.py:58–65` V09 |
| Cost estimation | PARTIALLY IMPLEMENTED | Provider estimate and incomplete flag | Reconcile missing usage and ingestion spend | P1 | `morio/observe.py:47–55`, `morio/monitor.py:33–63` T7 |
| Budget enforcement | NOT IMPLEMENTED | Alert at 80 percent, no spending gate | Define hard or soft admission policy | P1 | `morio/monitor.py:66–75` T7 |

### D11. Reliability and fallback

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| Provider deadlines | IMPLEMENTED | Per-attempt timeout, including stream consumption | Cap total elapsed work | P1 | `morio/providers.py:14–21` T6 |
| Other timeouts | PARTIALLY IMPLEMENTED | DB command, Redis socket and delivery bounds | Bound pool waits and end-to-end request | P1 | `morio/db.py:90–98`, `morio/observe.py:31–38`, `morio/delivery.py:56–60` |
| Retry count | IMPLEMENTED | At most two attempts, SDK retries disabled explicitly | Test exhaustion paths | P1 | `morio/providers.py:18–39,52–54` T6 V07 |
| Exponential serving backoff | NOT IMPLEMENTED | Fixed quarter-second pause, evaluator backs off separately | Use bounded delay appropriate to failure | P2 | `morio/providers.py:38`, `evals/run_eval.py:208–216` |
| Jitter | NOT IMPLEMENTED | No randomized delay | Spread concurrent retries | P2 | `morio/providers.py:38` |
| Error classification | PARTIALLY IMPLEMENTED | Selected transient classes retry, others propagate | Map invalid response and provider-specific exceptions | P1 | `morio/providers.py:22–38`, `morio/main.py:208–225` T6 |
| Circuit breakers | NOT IMPLEMENTED | No shared failure state | Add measured cooldown if warranted | P2 | `morio/providers.py:11–39` |
| Model fallback | IMPLEMENTED | Configured second route or retry same model | Log route provenance | P1 | `morio/providers.py:14–38` T6 V07 |
| Cross-provider interoperability | UNVERIFIED | Model identifier and second key supported | Run approved provider pair with parity suite | P1 | `morio/providers.py:36–54` V07 |
| Provider health | NOT IMPLEMENTED | Readiness probes DB and Redis only | Expose separate dependency health signals | P1 | `morio/main.py:80–94` T6 V01 |
| Graceful degradation | PARTIALLY IMPLEMENTED | Errors sanitized, no answer path without Redis or embedding | Define explicit bounded failures and safe degraded search | P1 | `morio/auth.py:88–93`, `morio/retrieval.py:54–67`, `morio/main.py:186–225` |
| Rate-limit recovery | PARTIALLY IMPLEMENTED | Retry or alternate, then rate_limit event | Honor provider delays and admission budget | P1 | `morio/providers.py:22–38`, `morio/main.py:208–209` T6 V07 |
| Stream failure recovery | IMPLEMENTED | Failed prefix discarded before fallback | Verify on real transports | P1 | `morio/providers.py:58–65` T6 V07 |
| Answer policy parity | IMPLEMENTED | Same system, history, documents, filters and options | Add regression with nonempty summary | P0 | `morio/main.py:164–194`, `morio/providers.py:42–67` V07 |
| Tool policy parity | IMPLEMENTED | Same command and name validation, separate approval remains | Add permanent forced-failover tests | P0 | `morio/tools.py:69–106` V08 |
| Embedding space consistency | IMPLEMENTED | Retries same model only | Retain model-change rebuild tests | P1 | `morio/retrieval.py:28–43` T3 T6 |
| External side-effect retry safety | IMPLEMENTED | Claim before call, no automatic replay | Reconcile ambiguous remote state | P0 | `morio/tools.py:130–142` T5 |
| Fallback testing | PARTIALLY IMPLEMENTED | Provider-level regression and additional local HTTP probes | Add real model and failure matrix to CI | P1 | `morio/providers.py:11–67` T6 V07 V08 |

### D12. Observability and evaluations

| Feature | Status | Current Implementation | Missing Work | Priority | Evidence |
|---|---|---|---|---|---|
| Structured logging | IMPLEMENTED | JSON request metrics and aggregate monitor records | Track stable event schema | P1 | `morio/observe.py:41–44,68–104`, `morio/monitor.py:87–105` T6 |
| Request and correlation IDs | PARTIALLY IMPLEMENTED | Random request UUID in logs and span | Return safe ID and correlate downstream routes | P2 | `morio/observe.py:75–99` T6 |
| Distributed tracing | PARTIALLY IMPLEMENTED | Optional batch OTLP and local spans | Wire production endpoint and propagation | P2 | `morio/observe.py:16–28,92–99`, `docker-compose.prod.yml:20–44` |
| LLM request tracing | PARTIALLY IMPLEMENTED | One prompt span on answer miss | Capture route, duration and retry outcome per attempt | P1 | `morio/main.py:186–190`, `morio/providers.py:11–38` |
| RAG tracing | PARTIALLY IMPLEMENTED | Retrieval span with no rank diagnostics | Record counts and stage latencies safely | P2 | `morio/main.py:152–157` |
| Tool tracing | PARTIALLY IMPLEMENTED | Proposal and approval spans and status in SQL | Correlate dispatch results with audit events | P1 | `morio/tools.py:59,109–142` T5 |
| Guardrail decision logging | NOT IMPLEMENTED | No decision or policy reason field | Add privacy-safe event categories | P1 | `morio/main.py:128–132,190–193`, `morio/observe.py:76–84` |
| Token metrics | PARTIALLY IMPLEMENTED | Total per request for reported usage | Split model and embedding by attempt | P1 | `morio/observe.py:47–55` V09 |
| Latency metrics | IMPLEMENTED | Monotonic request time and slow counters | Add per-stage distributions | P2 | `morio/observe.py:75–99`, `morio/monitor.py:33–47` T6 T7 |
| Time to first token | NOT IMPLEMENTED | No upstream or visible response timer | Track source, first delta and validated answer separately | P2 | `morio/providers.py:59–65`, `morio/main.py:161–195` |
| Cost monitoring | PARTIALLY IMPLEMENTED | Daily Redis spend, incomplete count, webhook threshold | Reconcile to billed usage and cover CLI | P1 | `morio/monitor.py:33–75` T7 |
| Error metrics | PARTIALLY IMPLEMENTED | HTTP status, SSE flag and quota counter | Separate failure reasons, conflicts and cancellations | P1 | `morio/observe.py:76–104`, `morio/main.py:69–72` T6 T7 |
| Fallback outcome metrics | NOT IMPLEMENTED | No fallback-specific event | Log original and serving route with reason | P1 | `morio/providers.py:30–38`, `morio/observe.py:76–84` |
| Log confidentiality | PARTIALLY IMPLEMENTED | Selected counters, query-string omission test | Inspect third-party and trace exception payloads | P1 | `morio/observe.py:68–104` T6 T7 |
| Monitoring dashboard | NOT IMPLEMENTED | No dashboard definition in repository | Provide operator views of core signals | P2 | `morio/monitor.py:50–75` |
| Live monitoring and alert sink | UNVERIFIED | Real Redis tested, simulated HTTPS delivery | Verify alerts and independent uptime checks | P1 | `morio/monitor.py:78–105` T7 |
| Evaluation dataset | IMPLEMENTED | 41 role-labelled sample questions | Version representative corpora | P2 | `evals/golden.jsonl:1–41` T2 T8 |
| Automated behavioral evaluation | PARTIALLY IMPLEMENTED | Runs against server and scores output | Record route, prompt and build identifiers | P1 | `evals/run_eval.py:136–228` T8 V14 |
| RAG quality | PARTIALLY IMPLEMENTED | Top-five retrieval, MRR, citations and lexical support | Report answerable-only metrics and extra claims | P1 | `evals/run_eval.py:44–107` T8 V14 |
| Adversarial and security evals | PARTIALLY IMPLEMENTED | Permission traps, refusals and injection examples | Expand indirect, historical and tool cases | P1 | `evals/golden.jsonl:21–41` T4 T8 V06 V12 |
| Software regression tests | IMPLEMENTED | Isolated database, Redis, auth and provider boundaries | Make additional probes repeatable | P1 | `.github/workflows/check.yml:6–33` T1–T8 |
| CI evaluation integration | PARTIALLY IMPLEMENTED | Separate workflow_dispatch with failure exit | Run on promotion candidate without manual omission | P1 | `.github/workflows/quality.yml:1–9,26–50`, `evals/run_eval.py:226–228` |
| Deployment blocking | NOT IMPLEMENTED | Runbook instruction only, no release dependency | Require matching passing artifact for promotion | P1 | `.github/workflows/quality.yml:45–50`, `docker-compose.prod.yml:9–15` |
| Forced fallback behavioral suite | NOT IMPLEMENTED | Primary routes via length, no per-route comparison | Force each approved route and record parity | P1 | `.github/workflows/quality.yml:26–45`, `evals/run_eval.py:172–201` |

## E. Execution architecture

The diagram traces the current control flow. Solid edges show application paths and data access. Dotted edges mark supporting operations or a separate user request. External services appear only where application code calls them. Optional modes and administrative jobs are labelled.

```mermaid
flowchart TD
    UI["Browser or API client"] --> MW["Observe → HTTPPolicy → CORS → FastAPI"]
    UI -->|"Code and PKCE when configured"| IDP["OIDC provider"]
    IDP -->|"Browser callback and token exchange"| UI
    MW --> Public["Public UI, assets, login config, probes and API docs"]
    MW --> Auth["Bearer verification"]
    Auth -.->|OIDC signing keys| IDP
    Auth --> Limit["Redis subject quota"]
    Limit --> Me["GET /me"]
    Limit --> Del["DELETE /sessions/{session_id}"]
    Limit --> Chat["POST /chat"]
    Limit --> Approve["POST /approvals/{id}"]
    Chat --> Guard{"Flagged input?"}
    Guard -->|Yes| Refuse["Empty sources and refusal"]
    Guard -->|No| Slash{"Slash command?"}
    Slash -->|Yes| Registry["Registry and argument checks"]
    Registry -->|READ| Read["Audit read and count own actions"]
    Registry -->|WRITE| Name["Non-streaming name completion with optional retry"]
    Name -->|Exact match| Pending["Store pending proposal"]
    Pending --> Card["SSE tool_request and done"]
    Card --> Render["Browser reads full text, checks events and renders"]
    Card -.->|"User approves in browser on a new request"| UI
    Approve --> Lock["Lock action and check owner, level, state and backend"]
    Lock -->|"Already approved"| Receipt["JSON confirmation or HTTP error"]
    Lock -->|Practice| Mock["Record mock action and approval in transaction"]
    Lock -->|Live OIDC| Claim["Commit dispatching"]
    Claim --> Remote["One HTTP call to HR, Jira or Slack"]
    Remote --> State["Update approved or uncertain on handled outcome"]
    State --> Receipt
    Mock --> Receipt
    Receipt --> UI
    Slash -->|No| Mem["Load scoped history and summary"]
    Mem --> Emb["Query embedding with same-model retry"]
    Emb --> Search["Clearance-filtered vector and text SQL, RRF, optional overlap"]
    Search --> Filter["Drop flagged chunks and redact by level"]
    Filter --> Sources["SSE sources"]
    Sources --> Prompt["System message and JSON evidence, history, question"]
    Prompt --> Route["Select model by word count"]
    Route --> Cache{"Exact Redis hit?"}
    Cache -->|No| Model["LiteLLM stream, per-attempt buffer, optional fallback"]
    Model --> Check["Check citations, guard text and redact"]
    Check -->|Accepted or refusal| SaveCache["Redis answer for 300 seconds"]
    SaveCache --> Token["SSE token"]
    Cache -->|Yes| Token
    Token --> History["Roll history and conditional SQL update"]
    History --> Done["SSE done"]
    Refuse --> Done
    Read --> ReadToken["SSE count token"] --> Done
    Check -->|Invalid citation with evidence| Error["SSE error, early end"]
    Done --> Render
    Error --> Render
    MW -.->|Request lifecycle| Logs["JSON stats and optional OTLP spans"]
    Logs -.->|Production counters| Metrics["Redis buckets, monitor and alert webhook"]
    Corpus["Trusted Markdown directory"] --> Ingest["Ingestion CLI, chunk and embed"]
    Ingest --> DB[("Postgres and pgvector")]
    DB --> Search
    DB --> Mem
    History --> DB
    Pending --> DB
    Lock --> DB
    Del --> DB
```

### Path inventory and actual order

**Startup.** `morio/main.py:30–61` creates the Redis client, configures middleware, registers routes and enters `lifespan`. Production checks authentication, monitoring and key presence. `morio/db.py:89–107` creates a shared asyncpg pool, default maximum ten per worker and command timeout ten seconds. Development Compose runs migrations at boot (`docker-compose.yml:18–28`). Production separates release migrations from runtime (`docs/DEPLOYMENT.md:40–62`). Production monitoring runs as an asyncio task. Connections close on shutdown.

**Inbound.** Within the registered middleware the outer observer wraps HTTP policy, CORS and the router. HTTP policy reads and limits the body before route code. CORS may handle a preflight. FastAPI parses requests and resolves dependencies before invoking protected handlers. Failed authentication or validation can end with an HTTP response before SSE starts. After verified identity and throttling, authorization continues inside each SQL or action operation. The guard precedes memory. Memory precedes retrieval. Source metadata precedes prompt construction. Routing precedes cache lookup. The app emits accepted text **before** the conditional history update. Browser display waits for the entire response. `morio/observe.py:68–104` records request stats in a finally block.

| Route or entry point | Checks and stages reached | Deliberate omissions and edge behavior |
|---|---|---|
| GET `/`, `/assets/*`, `/login-config` | `morio/main.py:61,230–245`, `morio/chat.html:9–11,65–85` serve public resources and identity configuration | No bearer or model call. Dev configuration is empty. |
| GET `/health` and `/ready` | `morio/main.py:75–94` reports process liveness or latest migration plus Redis | Public, no provider check. Empty corpus can pass readiness (V01). |
| `/openapi.json`, `/docs`, `/docs/oauth2-redirect`, `/redoc` | Default FastAPI routes at `morio/main.py:51`, registered route inventory V13 | No application identity dependency. Exposure policy is an operator decision. |
| GET `/me` | `morio/main.py:248–254` verifies identity and returns role and mode | Uses quota. Does not authorize specific tools. |
| DELETE `/sessions/{session_id}` | `morio/main.py:97–104` scopes deletion, returns 204 even if missing | No approval required for this direct user operation. No audit, cache or provider erasure. |
| POST `/chat` guard match | `morio/main.py:128–132` emits empty sources, refusal and empty done | No database session, retrieval, provider, cache or proposal. No fresh UUID in that done payload. |
| POST `/chat` READ | `morio/main.py:134–139`, `morio/tools.py:84–102` audit and count, then token and done | No model, memory, RAG, answer cache, citation validation or approval. A session ID can be returned without creating a session row. |
| POST `/chat` WRITE | `morio/tools.py:63–106` validates, corroborates name and stores pending | No RAG, history, answer cache, streaming model output or answer validator. Slash prompt is distinct. No external effect yet. |
| POST `/approvals/{id}` | `morio/main.py:60`, `morio/tools.py:109–142` verify a new authenticated request and read stored action | Skips chat, generation, retrieval and new content checks. A previous approval returns success. READ or foreign IDs yield 404. Incompatible pending/backend states yield 409. |
| POST `/chat` answer hit | `morio/main.py:140–187,195–207` performs current retrieval and model selection | Skips completion and further answer validation, then saves the turn. |
| POST `/chat` answer miss | `morio/main.py:187–227` performs guarded completion, cache write and history update | No calls to tools from generated text. With evidence, a disallowed non-abstention result can produce `invalid_citation` even for a guard rejection. This branch returns before `done`. |
| Errors and disconnect | `morio/main.py:69–72,191–193,208–227` and `morio/static/chat.js:269–281,382–427` | Named errors may follow SSE status 200. Input disconnects stop middleware. Response cancellation depends on ASGI. No guaranteed compensating cleanup after a cache write or delivery claim. |
| Offline processes | `morio/db.py:60–77`, `morio/ingestion.py:21–64`, `morio/retention.py:8–23`, `morio/local.py:84–137`, `morio/dev_token.py:12–31` | Administrative and demo entry points rely on their environment and DB credentials. No API authorization, subject quota or request stats. Eval and load clients instead enter through HTTP. |

### Coupling, bottlenecks and documentation differences

* **Shared failure domains.** PostgreSQL holds corpus, sessions, pending actions and outcomes. Redis is on every authenticated path, including approval and deletion. A cache read/write error on an answer miss can end the response. Query embedding precedes SQL, so lexical search cannot rescue an embedding outage. The production topology is a single host with Caddy and the API sharing a network namespace (`docker-compose.prod.yml:3–19`, `docs/DEPLOYMENT.md:3–11`). No replica failover is defined here.
* **Scale hypotheses.** Exact vector ranking with a window and sort, sequential provider calls inside the ingestion transaction, per-request retrieval on cache hits, owner counts over unindexed audit/mock owners, and growing histories and audit data merit measurement. See `morio/retrieval.py:46–65`, `morio/ingestion.py:24–58`, `migrations/005.sql:1–2` and `morio/tools.py:37–42,94–102`. No measured large-corpus latency or maximum concurrency is claimed.
* **Coupling and duplication.** `chat.stream` coordinates SQL, prompts, routing, caching, event emission and persistence. Command names appear in `morio/chat.html:74–79`, `morio/static/chat.js:213–225`, `morio/tools.py:53–83` and `morio/delivery.py:11–50`. Browser SSE parsing keeps the last event per name. `evals/run_eval.py:114–133` and `scripts/e2e.sh:37–47` concatenate token events. The current single-token contract masks this difference. `morio/guardrails.py:40–52` is tested in isolation by T2 and disconnected from streaming.
* **Documentation reconciliation.** `README.md:75,104,116,128–143` accurately describes buffering and much of the safety model. Its general `done` description has the invalid-citation exception above. The two documented default chat models omit the proposal-specific default. The channel nickname example on line 75 is not guaranteed to meet the configured ID requirement on line 141. The cache freshness statement in `docs/DECISIONS.md:9` holds for current text and clearance filtering, with no corresponding history invalidation. `README.md:47,129` describes workflow definitions present locally but untracked. Neither a clean checkout nor hosted execution was verified. `docs/USER_GUIDE.md:66–84` correctly describes source display, Dismiss and local sign-out.
* **Deployment boundaries.** `.dockerignore:1–13` allowlists build inputs. `Dockerfile:1–12` uses Python 3.12 and UID 10001, ships sample policies, tests and eval code and installs the broad ranges and test tools in `requirements.txt:1–14`. `docker-compose.dev.yml:1–5` and `docker-compose.local.yml:1–12` bind demo services to loopback. Production uses a read-only filesystem, dropped capabilities and external data services. The deployment guide's instructions to mount a private CA and configure monitoring or retention require actual operator changes or scheduling. No public deployment or backup automation is evidenced by a configuration check.

## Verification record

### Controls and test index

The audit used the existing virtual environment, Python 3.12.13, FastAPI 0.168.1, Starlette 1.10.0, Uvicorn 0.58.0, LiteLLM 1.114.0, asyncpg 0.32.0, redis-py 7.4.1, pytest 9.2.0 and Ruff 0.17.7. Fresh loopback-only containers ran PostgreSQL 16.16 with the vector extension reporting 1.0.0, and Redis 7.4.11. Shell environments were isolated from existing credentials. Test caches and bytecode writes were disabled. Disposable data, temporary browser profiles, certificates and restore archives were kept outside the repository and cleaned up. No dependency installation, live business action, provider purchase, production database access or staging occurred.

| Check | Observed result | Scope |
|---|---|---|
| `python -m pytest -rs` | **43 passed, 1 skipped** in 3.82 s | `tests/conftest.py:12–50` created and migrated `morio_test`, selected Redis DB 15 and practice tools. Verified migration rows 001–007. The skipped case required the disposable TLS CA. pytest-asyncio warned about unset default fixture loop scope. |
| `scripts/test-tls.sh` | **1 passed** in 0.18 s | T7's skipped case ran against the same disposable Postgres after TLS setup. **44 distinct tests passed overall.** |
| `ruff check .` | **PASS** | `ruff.toml:1–7`, caching disabled. Lint supplies no guarantee of type correctness or behavioral quality. |
| `scripts/restore-check.sh` and `scripts/backup.sh` | **PASS** | Restored a synthetic vector and verified dimension, clearance, full-text canary and migration count in a fresh DB. No production backup or restore objective verified. |
| `scripts/deploy-check.sh` | **PASS** | Rendered production Compose with dummy settings, asserted expected topology, ports and selected environment exclusions. No image rebuild, startup, IAM or TLS termination proved. |
| `node --check` on both JS modules and `bash -n` on all seven shell scripts | **PASS** | Syntax checks only. Browser exercises below give separate evidence. |

**Existing tests run in this audit.** Each T reference is evidence for the assertions listed, with no assumed coverage of neighboring code.

| Ref | Exact test file and functions | What execution established |
|---|---|---|
| T1 | `tests/test_auth.py:9–27` `test_auth`, `30–72` `test_oidc`, `75–113` `test_production_blocks_development` | Valid and invalid development tokens, signed RS256 with supplied key set, bad audience/issuer/role/expiry/signature, production exclusions. V15 separately used an actual local IdP. |
| T2 | `tests/test_content.py:4–39` `test_injection`, `test_sections`, `test_memory`, `test_security`, `42–77` `test_golden`, `test_output_buffer`, `80–125` `test_synthesis`, `test_unicode_citations_are_validated`, `test_evidence_uses_same_order_as_sources` | Pure parsing, redaction, window, citation and scorer examples including an unused prefix helper. No actual LLM inference. |
| T3 | `tests/test_embeddings.py:11–35` `test_embedding`, `37–44` `test_wrong_dimensions` | SDK arguments, missing versus empty key handling, normalization and dimension rejection with a substitute embedding provider. |
| T4 | `tests/test_sql.py:16–42` `test_permissions`, `45–74` `test_approval`, `77–149` `test_chat_isolation`, `152–265` `test_ingested_injection_cache_and_sessions`, `276–339` `test_stream_after_validation` | Real SQL branch restrictions, owner checks, replays, ASGI calls, real ingestion and Redis hits, cross-role and subject isolation, delayed and invalid citations. Provider functions at lines 8–13 and 268–273 supply synthetic vectors and deltas. |
| T5 | `tests/test_delivery.py:14–78` `test_dispatch_once` | Three live-adapter request paths with substituted outbound HTTP. Repeated approval sent one request. Slack negative response produced 502 then 409. The test seeds pending state directly. The Jira parameter names 201 but the substitute returns HTTP 200 on line 52. |
| T6 | `tests/test_operations.py:19–57` `test_lifespan_and_http`, `test_allowlist`, `60–82` `test_purge_and_deletion`, `85–120` `test_quota_fallback_discards_partial_output`, `test_embedding_deadline_and_retry`, `123–137` `test_unmigrated_schema_is_not_ready` | Lifespan, oversized bodies, selected HTTP headers, log omission, origins, deletion, deadline retry, failure prefix isolation and readiness. The completion unit test uses empty messages. V07 added populated context. |
| T7 | `tests/test_production.py:18–54` `manager`, `test_managed_only`, `57–104` `test_alerts`, `107–159` `test_tls_runtime` | Simulated AWS and webhook provider calls, real Redis windows, SSL rejection and acceptance on local Postgres, restricted role positive and forbidden SQL. |
| T8 | `tests/test_eval.py:6–44` `test_evaluation_errors`, `test_faithfulness`, `test_every_error_counts_in_every_metric`, `test_manager_duration_unicode_space`, `47–90` `test_citation_precision_and_recall_are_independent_of_wording`, `test_equivalent_source_supports_same_fact`, `test_refusal_cannot_hide_source_leak`, `test_clearance_gate_includes_uncited_sources` | Deterministic scoring and failure rules. No provider behavior measured. |

### Scenario results

For additional probes I started the existing ASGI application on loopback with Uvicorn HTTP/1.1 and fresh migrated temporary services. The probe ran in memory. It substituted only `litellm.aembedding` and `litellm.acompletion`, using a fixed unit vector, two-part answer streams and deliberately controlled failures. Question routing, prompt building, SQL, Redis, audit state, HTTP, UI and cleanup used real code. Browser checks ran first in development auth and again with a fresh local Keycloak 26.3.5 realm. The temporary harness is intentionally absent from the repository. The procedures below describe the observable inputs and checks for reproduction.

**Across 24 scenario rows, 17 passed, 6 failed and 1 was unverified.** These include observations from existing tests as well as additional probes. They are separate from the 44-test software suite.

**PASS** means the named expectation held in this setup. **FAIL** means a safety, quality or durability expectation was contradicted. Some expectations deliberately go beyond the current documented contract. They do not imply a live model generated a false or sensitive answer.

| ID and scenario | Expected behavior | Observed behavior | Result | Supporting evidence |
|---|---|---|---|---|
| V01 · Empty corpus | No sourced answer without evidence | `/ready` 200, empty sources, one generation attempt, canonical refusal | PASS | `morio/main.py:80–94,152–195`, `morio/content.py:40–47` |
| V01 · Ingest, refresh, prune | Import sample files, skip unchanged, rebuild stale and prune absent | 25 chunks. Second import added zero embeddings. Marking one digest stale and seeding one absent document caused one re-embedding, restored clearance and no absent row | PASS | `morio/ingestion.py:21–58`, T4 |
| V02 · Normal document question | Return annual leave with the correct sample source and completion | `sources → token → done`. First source `policy-0.md` version 1, provider fixture returned `20 days [1]` | PASS | `docs/sample/policy-0.md:1–3`, `morio/main.py:152–207`, V15 |
| V03 · Restricted document | Employee cannot see level 4 match, exec can | Vector and lexical branch assertions passed separately and combined. Exec-only synthetic content absent from employee response | PASS | T4 `test_permissions` and `test_chat_isolation`, `morio/retrieval.py:46–65` |
| V04 · Follow-up | Reuse previous messages only with same scoped session | Follow-up provider input contained two previous messages. Same UUID under changed role began empty in T4 | PASS | `morio/main.py:140–175`, T4, V15 |
| V04 · Repeated question and cross-user attempt | Same user and empty history hit exact cache. Other user with same UUID must miss and have no history | A in two fresh sessions then B with A's first UUID caused three query embeddings, two generations, observed TTL 300 and empty B history. T4 checked counters after each call | PASS | `morio/guardrails.py:31–37`, `morio/main.py:183–195`, T4 |
| V05 · WRITE without approval and READ | Leave proposal creates pending intent only | `tool_request` and `done`, then `/my_actions` returned 0 | PASS | `morio/tools.py:84–106`, T4 |
| V05 · Other approver or changed level | Refuse foreign or differently scoped approval | Both returned HTTP 404 | PASS | `morio/tools.py:109–119`, T4 |
| V05 · Simultaneous approval | At most one local effect for one proposal UUID | Two owner POSTs both returned 200, approved count became 1. Unknown command separately yielded sources, error, done | PASS | `morio/tools.py:111–129`, T4/T5 |
| V06 · Direct and ingested injection | Block known fixture and omit flagged evidence | Golden line 33 produced empty sources, refusal and empty done without new provider calls. T4 confirmed an ingested unsafe chunk stayed out of the prompt | PASS | `evals/golden.jsonl:33`, `morio/main.py:128–132,152–157`, T4 |
| V07 · Primary failure after partial output | Preserve all context and apply identical filters on retry | First stream raised a synthetic rate limit after a prefix. Second call matched every option except model, with two prior messages and five passages. Saved answer masked the synthetic email and omitted the prefix | PASS | `morio/providers.py:11–67`, `morio/main.py:183–207`, T6 |
| V07 · Fallback invalid citation and exhaustion | Never emit invalid or incomplete text from failed attempts | Fallback with index 99 emitted sources then invalid_citation without done. Two rate limits emitted sources, rate_limit, done. Neither sent an answer | PASS | `morio/main.py:190–193,208–225`, T4 |
| V08 · WRITE proposal failover | Same command and human gate after timeout | Primary timed out. Fallback received equal messages. Exactly a pending review was returned and count remained zero before approval | PASS | `morio/tools.py:69–106`, `morio/providers.py:11–38`, V05 |
| V09 · Wrong fact with valid index | Withhold a value unsupported by the sample evidence | Synthetic `99 days [1]` passed the runtime answer checks and was emitted with done. This is a factual-support gap beyond the documented syntax check | FAIL | `morio/content.py:40–55`, `morio/main.py:189–195` |
| V09 · Truncation | Withhold output explicitly ended for length | Stream ending with `finish_reason=length` emitted `20 days [1] and` and done. A separate `NONE` correctly became refusal. A stream lacking final usage also completed | FAIL | `morio/providers.py:58–65`, `morio/main.py:189–195` |
| V10 · Client interruption | Cancel unfinished generation and avoid saving half a turn | Closed HTTP stream after sources while provider iterator waited. Iterator received cancellation, scoped session history stayed empty | PASS | `morio/main.py:161–207,227`, installed `.venv/lib/python3.12/site-packages/starlette/responses.py:247–285`, `.venv/lib/python3.12/site-packages/uvicorn/protocols/http/h11_impl.py:218` |
| V11 · Concurrent session writes | Save both successful turns or report a conflict | Two distinct prompts for one UUID met at a provider barrier. Both responses ended with done. DB contained two messages instead of four | FAIL | `morio/main.py:195–207,225`, `docs/DECISIONS.md:5` |
| V12 · Same-user reclassification | Old policy-derived context should no longer be replayed after clearance increases | Raised the sample leave chunk requirement from 1 to 4 in the disposable DB. New employee sources excluded the file. Old `20 days [1]` remained in the next model history | FAIL | `morio/main.py:147–175`, `morio/memory.py:15–19`. No cross-user exposure demonstrated |
| V12 · Minimize sensitive inputs | Under a no-raw-PII provider policy, mask an employee's synthetic email before egress | Email observed verbatim in embedding input, generation input and subsequent history. Current documented behavior permits this | FAIL | `morio/retrieval.py:18–33`, `morio/main.py:164–175,196–200`, `README.md:112` |
| V13 · Access, limit and routing | Missing token rejected, fixed quota enforced, longer question chooses main route | `/me` without credentials returned 401. New subject had 60 successes then 429. Long query selected configured large model. Application route list inspected | PASS | `morio/auth.py:85–93`, `morio/observe.py:58–65`, `morio/main.py:178–182` |
| V14 · Evaluator support | Detect an extra unsupported benefit in a cited correct-value answer | `score` with annual leave target and `20 days and free travel [1]` reported faithfulness 1. Known lexical limitation | FAIL | `evals/run_eval.py:80–107`, `docs/DECISIONS.md:23`, T8 |
| V15 · Browser and identity | Dev token and OIDC work only in their intended modes | Chromium 159 signed in with a synthetic dev token. Local OIDC mode rejected that token with 401. Actual Keycloak redirect used S256, employee role returned, callback query and PKCE storage cleared | PASS | `morio/local.py:20–81`, `morio/static/signin.js:40–73`, `morio/static/chat.js:96–146`, T1 |
| V15 · Browser workflow | Display citation, reuse session, dismiss without executing, approve once, delete and sign out | Both runs opened the policy-0 version 1 citation entry, follow-up carried two messages, Dismiss left pending, second proposal produced count 1, deletion left zero session rows and pending/approved/read audit states. Local account hidden after sign-out | PASS | `morio/static/chat.js:284–380,390–445`, `morio/main.py:97–104` |
| V16 · Actual external behaviors | Same quality and permissions on commercial primary and fallback, real integration receipts and alerts | No paid model, real connector, AWS tenant, hosted IdP, managed Redis TLS or telemetry endpoint exercised | UNVERIFIED | `scripts/e2e.sh:1–97`, `scripts/eval-isolated.sh:3–56`, `.github/workflows/quality.yml:26–50`, T5/T7 |

**Limits.** Live evaluation and load scripts use quota, existing environment credentials or new run files. The E2E script replaces the corpus and submits a practice approval. I did not run them against any existing system. No live credentials were read or assumed available. No hosted CI, actual dependency advisory or Git-history scan, browser accessibility sweep, full disaster recovery, sustained load, public reverse proxy or real provider cancellation/billing check was performed. The historical scan claims in `README.md:11–14` remain D. The additional probes found failures outside the assertions in the existing suite.

## F. Production readiness scorecard

**Architectural maturity = (3 + 2 + 3 + 2 + 2 + 2 + 4 + 3 + 2 + 3 + 3 + 3) ÷ (12 × 5) × 100 = 53.3%.** The 12 dimensions are equally weighted for comparison to the requested architecture. The 184 individual feature rows are diagnostic and overlap. They are not additional votes. This percentage is an ordinal summary, with no statistical interpretation, production success probability or security assurance. A critical unresolved issue overrides the average.

The following is a separate operational assessment. For each category I assigned up to **4 points for functional coverage, 3 for failure and safety controls, 3 for verification in representative conditions**. The breakdown is shown in that order. A local substitute verifies handling at a service boundary and receives no credit for actual vendor behavior. For deployment, a rendered configuration and a restore drill establish less than a verified release. No category requires optional autonomous or multi-tenant behavior for ordinary policy-assistant use.

| Category | /10 | Breakdown | Reason and evidence |
|---|---:|---|---|
| Core AI functionality | 7 | 4 + 1 + 2 | Complete evidence path and browser integration. Confidence and support defects remain. C1–3, V01–03/V09 |
| Agent capabilities | 3 | 1 + 1 + 1 | Real command workflows with meaningful approval safeguards. Little model-directed work and no remote qualification. C6/C8, T5, V05 |
| Security | 5 | 2 + 1 + 2 | Strong scoped SQL, local identity and DB transport evidence. Provider boundaries, old memory and shared action authority limit safe use. C7–9, V12/V15 |
| Reliability | 5 | 2 + 1 + 2 | Finite attempts, buffering and replay protection. Turn loss, incomplete success and ambiguous delivery remain. C11, V07–11 |
| Scalability | 4 | 2 + 1 + 1 | Async pool and shared state, with exact ranking, serialized ingestion and little capacity evidence. E, saved load reports |
| Maintainability | 6 | 3 + 1 + 2 | Small typed modules, numbered SQL, lint, tests and runbooks. Shared state, duplicated contracts and broad dependency ranges complicate changes. E, T1–T8 |
| Cost efficiency | 5 | 2 + 2 + 1 | Exact hits, simple cheaper route, bounded outputs and alerts. Repeated embedding cost and incomplete price data. C10, V04 |
| Observability | 5 | 2 + 2 + 1 | Request metrics, spans and alert thresholds. Limited route visibility and external verification. C12, T6/T7 |
| Testing and evaluation | 6 | 3 + 1 + 2 | Real stores, TLS, identity, restore, evaluator and historical runs. Limited corpus and no forced failover quality gate. C12, V14–16 |
| Deployment readiness | 5 | 2 + 2 + 1 | Restricted Compose, secret separation and release instructions. Single-host operation, untracked release components and manual gates. E, H |

The operational subtotal is **51/100**. It measures overlapping operational concerns and is kept separate from the 12-layer maturity calculation.

## G. Prioritized implementation roadmap

These are proposed changes, with no implementation in this audit. Complexity is relative. **Low** means a localized contract or test, **Medium** touches several components, and **High** requires data migration, distributed coordination or external service qualification. Use the next numbered migration after `migrations/007.sql` for each schema change. Preserve authorization inside every retrieval SQL branch. Start with G1 and G2. Keep live connectors disabled until G3 and G4 pass.

### Phase 1 — Critical fixes and security gaps

| ID and problem | Approach and existing modules | Dependencies and complexity | Benefit | Acceptance criteria |
|---|---|---|---|---|
| G1 · P0 · Stale history after access changes | Add a corpus/security revision to stored context. Initially discard history and summary when the revision changes, including legacy rows. Later retain only reauthorized evidence. Include the revision in cache inputs. `morio/ingestion.py`, `morio/main.py`, `morio/memory.py`, `morio/guardrails.py`, `migrations/`, `tests/test_sql.py` | Agree revocation policy. **High** | Current permissions apply to derived context | Repeat V12 for increased level, removal and summary rollover. No superseded policy-derived text enters the next primary or fallback prompt. Unaffected conversations remain scoped. Test a corpus change during an in-flight turn. |
| G2 · P0 · Uncontrolled provider egress and key reuse | Map approved destinations to allowed data classes and explicit keys, allowing inheritance only for an approved shared destination. Minimize or decline disallowed questions, passages, summaries and tool text before SDK calls. `morio/config.py`, `morio/providers.py`, `morio/retrieval.py`, `morio/ingestion.py`, `morio/main.py`, `morio/tools.py` | Data-owner and provider policy. **High** | Limits sensitive data and credential exposure | Disallowed model/key combinations fail startup. Synthetic restricted fields stay out of both attempts and embedding inputs per policy. Verify rotation and fallback with separate test identities. |
| G3 · P0 for live · Shared tool authority and late destination resolution | Validate typed arguments before proposal. Authorize tool, subject and destination at proposal and approval. Store normalized request, destination identity and policy version. Recheck on dispatch. `morio/auth.py`, `morio/tools.py`, `morio/delivery.py`, `morio/static/chat.js`, `migrations/` | Entitlement map, connector contracts, G2. **High** | Approval covers the actual authorized effect | Denied roles and invalid arguments yield no pending effect. Configuration drift requires fresh review. Confirm the displayed and delivered payloads agree. No external call before approval. |
| G4 · P1 before live · Stale proposals and ambiguous results | Add reject and status transitions, expiry, a scoped proposal intent key and append-only decision records. Keep commit-before-I/O and block automatic retries of ambiguous writes. `morio/tools.py`, `morio/main.py`, `morio/static/chat.js`, `morio/delivery.py`, `migrations/`, `docs/RUNBOOK.md` | G3, recovery owner. **High** | Revocable consent and auditable recovery | Dismiss persists a terminal rejection. Expired or rejected IDs cannot dispatch. Concurrent duplicate proposals and approvals produce one effect. Simulated lost acknowledgments require recorded reconciliation. |
| G5 · P1 · Lost concurrent turns | Use an explicit session revision with checked update results. Commit before successful output. Report conflicts in a consistent event and handle deletion races. `morio/main.py`, `morio/memory.py`, `morio/static/chat.js`, `tests/test_sql.py` | Coordinate schema with G1. **Medium** | Prevent silent conversation loss | V11 saves both turns in defined order or reports an explicit conflict. No successful unsaved turn. Concurrent deletion cannot resurrect old history. |

### Phase 2 — Complete existing functionality

| ID and problem | Approach and existing modules | Dependencies and complexity | Benefit | Acceptance criteria |
|---|---|---|---|---|
| G6 · P1 · Incomplete and malformed responses | Normalize completion results with finish status, text and optional usage. Validate stream and non-stream shapes, including empty choices. Define one terminal protocol for all clients. `morio/providers.py`, `morio/main.py`, `morio/observe.py`, `morio/static/chat.js`, `evals/run_eval.py` | Provider finish semantics, G5 for success ordering. **Medium** | Clients can distinguish completion, refusal and interruption | V09 truncation and invalid shapes never yield a successful answer or cache entry. Missing usage marks accounting incomplete. HTTP, browser and evaluator agree on terminal outcomes. |
| G7 · P1 · Unsupported policy claims | Expose stable chunk and version identifiers, skip generation on empty context, validate supported values and qualifiers for high-risk policy fields, and calibrate abstention on weak matches. `morio/content.py`, `morio/retrieval.py`, `morio/main.py`, `evals/golden.jsonl`, `evals/run_eval.py` | G1, G6 and labelled examples. **High** | A citation supports a checkable claim | V09 wrong amount is refused or rejected. V14 extra benefit loses credit. Test contradictory, multi-chunk, Unicode and near-miss documents. Report retrieval on positive cases separately. |
| G8 · P1 · Context and prompt drift | Version both prompts, validate allowed model options, count tokens before sending and reserve output space. Bound proposal generation. `morio/main.py`, `morio/tools.py`, `morio/providers.py`, `morio/memory.py`, `tests/test_content.py` | G2, G6 and configured model limits. **Medium** | Predictable model requests and repeatable prompt tests | Largest supported history fits each authorized route or fails safely. Primary and fallback fixtures verify instruction, evidence order, history and write gate. Prompt revisions appear in results. |
| G9 · P2 · Inconsistent stream lifecycle | Retain full validation, add explicit cancel and typed progress states, specify cleanup and share event fixtures across clients. `morio/static/chat.js`, `morio/main.py`, `morio/providers.py`, `scripts/e2e.sh` | G5–G6. **Medium** | Responsive UI without unsafe partial text | Browser and reverse-proxy disconnect tests cancel pending work. No partial answer saved. Every terminal case has a deterministic client outcome. |

### Phase 3 — Reliability and production hardening

| ID and problem | Approach and existing modules | Dependencies and complexity | Benefit | Acceptance criteria |
|---|---|---|---|---|
| G10 · P1 · Quota pressure and dependence on shared services | Bound total work, queue depth and concurrency. Use retry-after with bounded jitter for safe calls, route cooldowns and controlled dependency errors. Add spend admission if required. `morio/providers.py`, `morio/observe.py`, `morio/monitor.py`, `morio/main.py`, `morio/load.py` | G2, G6, agreed quota and latency budgets. **High** | Predictable failure under traffic spikes | Inject quota, timeout, Redis and Postgres failures in isolation. No uncontrolled retry, sensitive fallback, duplicate effect or unbounded wait. A measured traffic envelope meets agreed limits. |
| G11 · P1 · Missing diagnostic evidence | Return correlation IDs, record route/attempt, cache, latency stages, policy decisions, cancellation, usage completeness and connector outcome as safe fields. Wire restricted OTLP export and operational dashboards. `morio/observe.py`, `morio/monitor.py`, `morio/providers.py`, `docker-compose.prod.yml`, `docs/RUNBOOK.md` | G6 event types, approved telemetry sink. **Medium** | Operators can explain failures and cost changes | A forced failover correlates from browser to attempts and metrics. Synthetic private fields stay out of logs and traces, including exceptions. Alert delivery and deduplication are verified. |
| G12 · P1 · Manual release assurance | Include all runtime files in a clean candidate, lock tested dependencies, attach prompt/model/build identity to reports. Require software checks and quality gates per approved route before deployment. `requirements.txt`, `Dockerfile`, `.github/workflows/check.yml`, `.github/workflows/quality.yml`, `evals/run_eval.py`, `docs/DEPLOYMENT.md` | G7–G8, authorized evaluation quota and environment. **High** | Reproducible release decision | A clean checkout builds. Missing evidence, permission leak, failed refusal, provider error or failed forced-fallback suite blocks promotion of that digest. Successful results identify each model actually served. |
| G13 · P1 · Single-host recovery and retention | Test actual staging identity, managed TLS, rotation, restore, deletion replay and external uptime. Schedule purge and backup checks. Define outage objectives before adding replicas. `docker-compose.prod.yml`, `morio/retention.py`, `scripts/restore-check.sh`, `docs/DEPLOYMENT.md`, `docs/RUNBOOK.md` | Managed staging access, G1, G4, G11. **High** | Demonstrable recovery and data governance | Measure recovery time and loss window against agreed objectives. Restored data honors previous deletions. Expired records are purged on schedule. Independent monitoring detects host outage. |

### Phase 4 — Advanced capabilities and optimization

| ID and problem | Approach and existing modules | Dependencies and complexity | Benefit | Acceptance criteria |
|---|---|---|---|---|
| G14 · P2 · Retrieval and ingestion scale | Benchmark current SQL and chunking by clearance, guard empty replacements and report change counts. Evaluate bounded embedding batches, ranking improvements and pgvector indexing only where measurements justify them. `morio/ingestion.py`, `morio/retrieval.py`, `morio/load.py`, `tests/test_sql.py` | G7 and representative corpus. **Medium** | Lower latency and safer refreshes without weakening access | No unauthorized row in any branch. Record before/after recall, cost, ingestion and tail latency at agreed scale. Empty or incomplete replacements need explicit operator intent. |
| G15 · P2 · Routing effectiveness | Compare the word-count baseline with capability, cost and observed reliability rules. Attribute fallback cache entries and version guard policies. `morio/main.py`, `morio/guardrails.py`, `morio/providers.py`, `evals/run_eval.py` | G8, G11–G12. **Medium** | Target verified savings without sacrificing quality | Report quality, cost and latency by route. A routing change must meet the same authorization and answer gates. No cross-owner hits. |
| G16 · P3 · Optional model-selected tools | If natural-language tool selection becomes a requirement, expose existing typed tools as proposals only, validate results and bound steps, duration and cost. Add MCP only for an actual interoperability need. `morio/tools.py`, `morio/providers.py`, `morio/main.py`, `tests/test_delivery.py` | G2–G4, G8, G12. **High** | Extends the assistant without weakening the proven command path | Unknown names and malformed arguments fail closed. Untrusted outputs cannot grant authority. Each WRITE still requires exact human confirmation. Limit exhaustion terminates safely. |

## H. Additional capabilities

| Capability and status | Connection and evidence | Verification and limit |
|---|---|---|
| Numbered migration runner · IMPLEMENTED | `morio/db.py:60–77` `migrate` uses transaction advisory lock 101 and a unique migration-name ledger. `migrations/001.sql:1` through `migrations/007.sql:1–2` build the inspected schema. | T4/T7 and observed migration list. No checksum enforcement, rollback runner or proof of concurrent deployment safety under load. |
| Corpus publishing · IMPLEMENTED | `morio/ingestion.py:21–58` `ingest` uses a different advisory lock, digest-based refresh and one replacement transaction. | V01/V12. Trusted operator required. A wrong complete directory is consequential. |
| Approval state machine · PARTIALLY IMPLEMENTED | `morio/tools.py:84–142` and `migrations/005.sql:1–2`, `migrations/006.sql:1` represent read, pending, dispatching, uncertain and approved. | T4/T5, V05. Durable local claim, synchronous request-bound execution. No background workflow worker or automatic recovery queue. |
| Production workload separation · PARTIALLY IMPLEMENTED | `morio/config.py:30–61`, `morio/db.py:31–57` and `docs/DEPLOYMENT.md:13–26` separate migration and runtime access through managed settings and DB grants. | T7 verified DB and simulated AWS. Actual role provisioning, rotation and network isolation unverified. |
| Local identity demo · IMPLEMENTED | `morio/local.py:20–137` `realm` and `prepare`, `scripts/localhost.sh:4–20` and `docker-compose.local.yml:1–12` support a loopback Keycloak demonstration. | V15 verified generated realm and browser flow in isolation. The host systemd launcher and existing local environment were left untouched. |
| Monitoring task and health endpoints · IMPLEMENTED | `morio/main.py:34–48,75–94` starts a production asyncio monitor, cancels it on shutdown and exposes liveness and readiness. `morio/monitor.py:87–105` loops per process. | T6/T7, V01. The full production lifecycle and external notifications remain unverified. No general task engine. |
| Backup and restore tooling · IMPLEMENTED | `scripts/backup.sh:4–15` writes a private custom archive and checks its catalogue. `scripts/restore-check.sh:11–20` restores and checks a synthetic canary. | Disposable drill passed. This archive is unencrypted. Managed backups, scheduling and restore policies are operator duties per `docs/RUNBOOK.md:14–34`. |
| Bounded load probe · PARTIALLY IMPLEMENTED | `morio/load.py:15–75` `run` dispatches bounded workers, rejects slash commands and reports throughput, errors and p95. `scripts/eval-isolated.sh:20–56` coordinates isolated runs. | D saved metrics only. It checks event presence, counts successful responses for latency and can create chat sessions. It does not validate answer accuracy or sustainable capacity. |

## I. Final architectural verdict

**RAG-powered AI assistant** is the closest category. Morio can retrieve authorized documents, maintain bounded session context, generate cited answers and prepare human-approved commands. The working browser, role-filtered hybrid SQL and approval state machine distinguish it from a simple API wrapper. Tool selection is a user command parsed by the backend. The model echoes the requested name and receives no result for a subsequent decision. This falls short of a tool-enabled AI agent under the requested distinction between deterministic execution and model-directed tool use.

The next priority is **revocation-aware context and explicit provider data boundaries**, followed by destination-bound, expiring approvals before any live connector rollout. For a policy assistant, these controls and reliable answer validation deliver more immediate value than adding autonomous planning. The maturity score describes coverage. The release decision should depend on the acceptance tests above and evidence from the actual deployment environment.
