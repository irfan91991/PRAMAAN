-- Keep the original fixture-account layout usable by existing callers.
CREATE TABLE sim_risk (
 account TEXT PRIMARY KEY REFERENCES sim_accounts(id), policy TEXT NOT NULL,
 basis_paise INTEGER NOT NULL, last_observed TEXT, halt_reason TEXT
);

CREATE TABLE sim_order_terms (
 order_id TEXT PRIMARY KEY REFERENCES sim_orders(id), approval_mark INTEGER NOT NULL,
 approval_volume INTEGER NOT NULL, approval_policy TEXT NOT NULL, execution_policy TEXT,
 approval_checks TEXT NOT NULL
);

CREATE TABLE sim_events (
 account TEXT NOT NULL REFERENCES sim_accounts(id), event_id TEXT NOT NULL,
 kind TEXT NOT NULL, observed TEXT NOT NULL, recorded TEXT NOT NULL,
 payload TEXT NOT NULL, outcome TEXT NOT NULL, version INTEGER NOT NULL,
 PRIMARY KEY(account,event_id)
);

CREATE TRIGGER require_fixture_account BEFORE INSERT ON sim_accounts
WHEN NOT EXISTS (SELECT 1 FROM runs WHERE id=NEW.id AND mode='fixture' AND parent_id IS NULL)
BEGIN
 SELECT RAISE(ABORT,'fixture account requires an isolated fixture root');
END;

PRAGMA user_version=4;
