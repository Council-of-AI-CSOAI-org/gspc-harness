CREATE TABLE IF NOT EXISTS observations (
 slot INTEGER PRIMARY KEY,
 observed_at TEXT NOT NULL,
 state TEXT NOT NULL,
 body TEXT NOT NULL,
 body_sha256 TEXT NOT NULL UNIQUE,
 predecessor_sha256 TEXT,
 trigger_kind TEXT NOT NULL CHECK(trigger_kind IN ('SCHEDULED','BOOTSTRAP'))
);
