# Security decisions

One deployment represents one company. Trusted publishers supply explicit department, numeric clearance and version on line one. Department describes provenance. Clearance alone authorizes. Replacing the corpus is atomic and requires a complete directory.

Answers may combine retrieved chunks. Streaming holds back incomplete words and potential sensitive spans. At completion we require citations within the current source list. These indices establish provenance but cannot prove every claim follows from the cited text. Clients must discard provisional tokens on errors. History uses five question-answer pairs and a rolling 1200-character extractive summary. User and clearance jointly partition sessions. Concurrent session updates use optimistic comparison and can lose a turn.

Only explicit slash commands enter tool handling. The model must confirm the requested write name and cannot modify arguments. POST with the same bearer identity and action UUID constitutes approval. Mock connectors persist intent locally. Future remote connectors must propagate delegated credentials and honor the UUID on retries.

HR and exec have PII access. Lower roles cannot propose writes containing recognized sensitive values because masking would hide what they approve. Exact caching includes identity, level, model, history and retrieved text. Retrieval repeats to invalidate stale permissions and document changes.

## Separate chat and embedding credentials

LiteLLM routes `groq/` models (`MORIO_MODEL` and `MORIO_CHEAP_MODEL`) to Groq with `MORIO_API_KEY`. Groq has no embeddings endpoint, so we use `MORIO_EMBED_MODEL=gemini/gemini-embedding-001` with `MORIO_EMBED_API_KEY` from Google AI Studio. Keep the full `AQ.` prefix on newly issued keys. For shared-provider deployments, an unset embedding key inherits the chat key. An empty value disables fallback.

We request exactly 1536 dimensions, reject mismatches and L2-normalize both query and document vectors for the existing `vector(1536)` columns. The ingestion digest includes the effective embedding model so switching models invalidates cached document embeddings.
