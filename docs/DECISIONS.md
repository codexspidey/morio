# Security decisions

One deployment represents one company. Trusted publishers supply explicit department, numeric clearance and version on line one. Department describes provenance. Clearance alone authorizes. Replacing the corpus is atomic and requires a complete directory.

Answers may combine retrieved chunks. Provider output stays buffered through validation and redaction. At completion we require citations within the current source list. These indices establish provenance but cannot prove every claim follows from the cited text. The API emits one validated answer token. History uses five question-answer pairs and a rolling 1200-character extractive summary. User and clearance jointly partition sessions. Concurrent session updates use optimistic comparison and can lose a turn.

Only explicit slash commands enter tool handling. The model must confirm the requested write name and cannot modify arguments. POST with the same bearer identity and action UUID constitutes approval. Mock connectors persist intent locally. Live connectors use service credentials and claim an action before dispatch. Uncertain outcomes require manual reconciliation.

HR and exec have PII access. Lower roles cannot propose writes containing recognized sensitive values because masking would hide what they approve. Exact caching includes identity, level, model, history and retrieved text. Retrieval repeats to invalidate stale permissions and document changes.

## Separate chat and embedding credentials

LiteLLM routes `groq/` models (`MORIO_MODEL` and `MORIO_CHEAP_MODEL`) to Groq with `MORIO_API_KEY`. Groq has no embeddings endpoint, so we use `MORIO_EMBED_MODEL=gemini/gemini-embedding-001` with `MORIO_EMBED_API_KEY` from Google AI Studio. Keep the full `AQ.` prefix on newly issued keys. For shared-provider deployments, an unset embedding key inherits the chat key. An empty value disables fallback.

We request exactly 1536 dimensions, reject mismatches and L2-normalize both query and document vectors for the existing `vector(1536)` columns. The ingestion digest includes the effective embedding model so switching models invalidates cached document embeddings.

## Golden evaluation and regression thresholds

The pre-prompt run after Unicode normalization used 33 golden cases (25 single-fact questions and eight refusals), seven seconds between calls and zero evaluator retries. All 33 completed. Recall@5, MRR, refusal decision accuracy, citation precision, citation recall and the faithfulness proxy each measured 1.00. This is a regression baseline for this corpus, not an estimate of production reliability.

Every metric averages over all attempted case IDs. Errors contribute zero across the board and also fail the run. A negative case earns answer credit only for the exact refusal. Permission measures whether every returned source has a known, authorized clearance and passes the case-specific exclusions. A leaked source fails every metric. On positive cases, a refusal fails the answer-versus-refuse decision. Retrieval uses the expected path in the top five.

On answerable cases each reference must resolve to a retrieved index. A malformed or out-of-range reference invalidates the entire citation set. Precision is the fraction of references that point to the golden document or a chunk with the expected fact. Recall is coverage of the single expected source or equivalent fact. No references score zero on both. Each sample document has one chunk, so matching a fact via the sample file is unambiguous. Multi-chunk documents require passage identity for equivalent-fact credit. Faithfulness also requires the expected value in the answer, with basic checks for negation and extra numbers. It cannot detect every unsupported claim.

We retain the established retrieval floors of 0.85 for MORIO_MIN_RECALL and 0.75 for MORIO_MIN_MRR and fixed 1.00 refusal and permission gates. The measured baseline supports a no-regression gate of 1.00 for MORIO_MIN_CITATION_PRECISION, MORIO_MIN_CITATION_RECALL and MORIO_MIN_FAITHFULNESS. Even one missed policy value or unsupported reference matters in a set of only 25 positive examples. The former exact-wording threshold does not transfer to provenance. These gates were chosen before running the revised prompt.

The revised prompt labels each passage with its exact citation, asks the model to preserve units and qualifiers, and uses temperature zero. The subsequent run used the same 33 cases, seven-second delay and zero evaluator retries. Cases 1–9 and 33 passed. Cases 10–32 returned rate limits and scored zero on all metrics, leaving 10/33 (30.30%) for each. A separate provider check found Groq's daily request limit exhausted while Gemini succeeded. The run fails all gates. It cannot establish an improvement or regression in answer quality.

A December 17, 2026 repeat with three seconds between cases and one evaluator retry completed cases 1–17 and 33. All completed cases passed. Cases 18–32 exhausted retries, leaving 18/33 for each metric. Groq reported zero remaining requests. Full prompt quality remains unresolved. Keep the eight additional challenge cases separate for baseline comparisons.

## December 19, 2026 live runs

Both [reports](../evals/results/2026-12-19.json) used fresh databases, the 25 sample documents, the 41 golden cases, Groq gpt-oss-20b and gpt-oss-120b, and Gemini embedding-001. Each load probe followed the evaluation and sent six annual-leave questions with distinct reference strings through two workers. The API request logs showed provider token usage on all six successful load requests.

| Pacing | Completed | Rate-limited cases | Recall | MRR | Refusal | Permission | Load errors | Load p95 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3 s, no evaluator retries | 28/41 | 13 | 0.683 | 0.671 | 0.683 | 0.683 | 6/6 | unavailable |
| 7 s, one evaluator retry allowed | 41/41 | 0 | 1.000 | 0.988 | 1.000 | 1.000 | 0/6 | 2.81 s |

Citation precision, citation recall and the faithfulness proxy were each 1.00 on the paced run. Both multi-document questions (34 and 35) have less than perfect reciprocal rank because the two required sources cannot both rank first. The aggregate MRR gate passed. The second load run achieved 1.19 successful responses per second. These small probes cover the configured provider accounts at two points in time. They cannot establish sustained capacity, reliability under quota pressure or quality on a different corpus.
