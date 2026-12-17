# Security decisions

One deployment represents one company. Trusted publishers supply explicit department, numeric clearance and version on line one. Department describes provenance. Clearance alone authorizes. Replacing the corpus is atomic and requires a complete directory.

Answers may combine retrieved chunks. Streaming holds back incomplete words and potential sensitive spans. At completion we require citations within the current source list. These indices establish provenance but cannot prove every claim follows from the cited text. Clients must discard provisional tokens on errors. History uses five question-answer pairs and a rolling 1200-character extractive summary. User and clearance jointly partition sessions. Concurrent session updates use optimistic comparison and can lose a turn.

Only explicit slash commands enter tool handling. The model must confirm the requested write name and cannot modify arguments. POST with the same bearer identity and action UUID constitutes approval. Mock connectors persist intent locally. Future remote connectors must propagate delegated credentials and honor the UUID on retries.

HR and exec have PII access. Lower roles cannot propose writes containing recognized sensitive values because masking would hide what they approve. Exact caching includes identity, level, model, history and retrieved text. Retrieval repeats to invalidate stale permissions and document changes.

## Separate chat and embedding credentials

LiteLLM routes `groq/` models (`MORIO_MODEL` and `MORIO_CHEAP_MODEL`) to Groq with `MORIO_API_KEY`. Groq has no embeddings endpoint, so we use `MORIO_EMBED_MODEL=gemini/gemini-embedding-001` with `MORIO_EMBED_API_KEY` from Google AI Studio. Keep the full `AQ.` prefix on newly issued keys. For shared-provider deployments, an unset embedding key inherits the chat key. An empty value disables fallback.

We request exactly 1536 dimensions, reject mismatches and L2-normalize both query and document vectors for the existing `vector(1536)` columns. The ingestion digest includes the effective embedding model so switching models invalidates cached document embeddings.

## Golden evaluation and regression thresholds

The pre-prompt run after Unicode normalization used 33 golden cases (25 single-fact questions and eight refusals), seven seconds between calls and zero evaluator retries. All 33 completed. Recall@5, MRR, refusal decision accuracy, citation precision, citation recall and the faithfulness proxy each measured 1.00. This is a regression baseline for this corpus, not an estimate of production reliability.

Every metric averages over all attempted case IDs. Errors contribute zero across the board and also fail the run. A negative case earns credit across metrics only for the exact refusal. On positive cases, a refusal fails the answer-versus-refuse decision. Retrieval uses the expected path in the top five.

On answerable cases each reference must resolve to a retrieved index. A malformed or out-of-range reference invalidates the entire citation set. Precision is the fraction of references that point to the golden document or a chunk with the expected fact. Recall is coverage of the single expected source or equivalent fact. No references score zero on both. Each sample document has one chunk, so matching a fact via the sample file is unambiguous. Multi-chunk documents require passage identity for equivalent-fact credit. Faithfulness also requires the expected value in the answer, with basic checks for negation and extra numbers. It cannot detect every unsupported claim.

We retain the established retrieval floors of 0.85 for MORIO_MIN_RECALL and 0.75 for MORIO_MIN_MRR and the 1.00 refusal gate (MORIO_MIN_REFUSAL). The measured baseline supports a no-regression gate of 1.00 for MORIO_MIN_CITATION_PRECISION, MORIO_MIN_CITATION_RECALL and MORIO_MIN_FAITHFULNESS. Even one missed policy value or unsupported reference matters in a set of only 25 positive examples. The former exact-wording threshold does not transfer to provenance. These gates were chosen before running the revised prompt.

The revised prompt labels each passage with its exact citation, asks the model to preserve units and qualifiers, and uses temperature zero. The subsequent run used the same 33 cases, seven-second delay and zero evaluator retries. Cases 1–9 and 33 passed. Cases 10–32 returned rate limits and scored zero on all metrics, leaving 10/33 (30.30%) for each. A separate provider check found Groq's daily request limit exhausted while Gemini succeeded. The run fails all gates. It cannot establish an improvement or regression in answer quality.
