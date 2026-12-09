CREATE TABLE IF NOT EXISTS sessions (
 id TEXT PRIMARY KEY, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
 id TEXT PRIMARY KEY, workspace TEXT NOT NULL REFERENCES sessions(id),
 parent_id TEXT REFERENCES runs(id), mode TEXT NOT NULL, status TEXT NOT NULL,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL, payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_by_workspace ON runs(workspace,created_at);
CREATE TABLE IF NOT EXISTS stages (
 run_id TEXT REFERENCES runs(id), stage TEXT NOT NULL, time TEXT NOT NULL, details TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS accounts (
 workspace TEXT PRIMARY KEY REFERENCES sessions(id), cash_paise INTEGER NOT NULL,
 version INTEGER NOT NULL, peak_paise INTEGER NOT NULL
);
PRAGMA user_version=1;
