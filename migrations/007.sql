ALTER TABLE sessions ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now();
CREATE INDEX sessions_updated_at ON sessions(updated_at);
