CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS documents (
 id text PRIMARY KEY, title text NOT NULL, source_url text NOT NULL,
 programme text, academic_year text NOT NULL, effective_from date NOT NULL,
 effective_to date NOT NULL, file_hash text NOT NULL, filename text NOT NULL,
 CHECK (effective_from <= effective_to)
);
CREATE TABLE IF NOT EXISTS passages (
 id text PRIMARY KEY, document_id text NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 page integer NOT NULL CHECK (page > 0), heading text NOT NULL, content text NOT NULL,
 embedding vector(1536), search_vector tsvector GENERATED ALWAYS AS
 (to_tsvector('english', heading || ' ' || content)) STORED
);
CREATE INDEX IF NOT EXISTS passage_search_idx ON passages USING gin(search_vector);
