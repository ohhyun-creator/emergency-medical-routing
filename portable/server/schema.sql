CREATE TABLE IF NOT EXISTS institutions (
 mode text NOT NULL CHECK (mode IN ('demo','live')),
 kind text NOT NULL CHECK (kind IN ('hospital','pharmacy','aed')),
 external_id text NOT NULL,
 name text NOT NULL,
 address text, phone text, latitude double precision, longitude double precision,
 metadata jsonb NOT NULL DEFAULT '{}',
 last_seen_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(mode,kind,external_id)
);
CREATE INDEX IF NOT EXISTS institutions_name_idx ON institutions(mode,kind,name);
CREATE TABLE IF NOT EXISTS collection_runs (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 mode text NOT NULL CHECK (mode IN ('demo','live')),
 kind text NOT NULL, query_key text NOT NULL,
 collected_at timestamptz NOT NULL DEFAULT now(),
 status integer NOT NULL,
 result jsonb, raw_responses jsonb NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS collection_runs_time_idx ON collection_runs(collected_at);
CREATE TABLE IF NOT EXISTS query_snapshots (
 mode text NOT NULL, query_key text NOT NULL,
 run_id bigint NOT NULL REFERENCES collection_runs(id) ON DELETE CASCADE,
 expires_at timestamptz NOT NULL,
 PRIMARY KEY(mode,query_key)
);
