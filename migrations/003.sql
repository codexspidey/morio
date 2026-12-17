ALTER TABLE chunks ADD COLUMN search tsvector GENERATED ALWAYS AS (to_tsvector('english',body)) STORED;
CREATE INDEX chunks_search ON chunks USING gin(search);
