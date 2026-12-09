CREATE TABLE live_books (
 workspace TEXT PRIMARY KEY REFERENCES accounts(workspace),
 quantity BIGINT NOT NULL DEFAULT 0 CHECK (quantity >= 0),
 basis BIGINT NOT NULL DEFAULT 0 CHECK (basis >= 0),
 mark BIGINT NOT NULL DEFAULT 0 CHECK (mark >= 0),
 observed TEXT, defensive INTEGER NOT NULL DEFAULT 0,
 halt_reason TEXT, provider TEXT, source_host TEXT, agreement_ref TEXT
);
CREATE TABLE live_orders (
 id TEXT PRIMARY KEY, workspace TEXT NOT NULL REFERENCES accounts(workspace),
 run_id TEXT NOT NULL REFERENCES runs(id), revision TEXT NOT NULL,
 side TEXT NOT NULL, quantity BIGINT NOT NULL, status TEXT NOT NULL,
 created TEXT NOT NULL, expiry TEXT, approval_policy TEXT NOT NULL, execution_policy TEXT,
 checks TEXT NOT NULL, approval_checks TEXT, approval_evidence TEXT, execution_evidence TEXT,
 UNIQUE(workspace, revision)
);
CREATE UNIQUE INDEX live_one_pending ON live_orders(workspace) WHERE status='pending';
CREATE TABLE live_fills (
 order_id TEXT PRIMARY KEY REFERENCES live_orders(id), observed TEXT NOT NULL,
 session_date TEXT NOT NULL, quantity_delta BIGINT NOT NULL, price BIGINT NOT NULL,
 fee BIGINT NOT NULL, cash_delta BIGINT NOT NULL, version BIGINT NOT NULL
);
CREATE TABLE live_bar_history (
 workspace TEXT NOT NULL REFERENCES accounts(workspace), observed TEXT NOT NULL,
 price BIGINT NOT NULL, volume BIGINT NOT NULL, opening TEXT NOT NULL, closing TEXT NOT NULL,
 PRIMARY KEY(workspace,observed)
);
CREATE TABLE live_action_history (
 workspace TEXT NOT NULL REFERENCES accounts(workspace), event_id TEXT NOT NULL,
 effective TEXT NOT NULL, payload TEXT NOT NULL, result TEXT NOT NULL,
 PRIMARY KEY(workspace,event_id)
);
CREATE TABLE live_action_exceptions (
 workspace TEXT NOT NULL REFERENCES accounts(workspace), event_id TEXT NOT NULL,
 payload TEXT NOT NULL, recorded_at TEXT NOT NULL, reason TEXT NOT NULL,
 PRIMARY KEY(workspace,event_id,recorded_at)
);
CREATE TABLE live_resets (
 workspace TEXT NOT NULL REFERENCES accounts(workspace), observed TEXT NOT NULL,
 recorded_at TEXT NOT NULL, reason TEXT NOT NULL, policy TEXT NOT NULL,
 PRIMARY KEY(workspace,observed)
);
PRAGMA user_version=7;
