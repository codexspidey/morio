Use Python 3.12, typed modules under morio, MORIO_ settings and morio.* loggers.
Keep authorization inside every retrieval SQL branch. Use numbered migrations.
Run python -m pytest and ruff check . against an isolated migrated Postgres with pgvector and Redis. Mock only provider calls. Never stage .env.
