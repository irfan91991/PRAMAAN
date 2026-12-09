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
 workspace TEXT PRIMARY KEY REFERENCES sessions(id), cash_paise BIGINT NOT NULL,
 version BIGINT NOT NULL, peak_paise BIGINT NOT NULL
);

CREATE TABLE sim_accounts (
 id TEXT PRIMARY KEY REFERENCES runs(id), cash BIGINT NOT NULL, qty BIGINT NOT NULL,
 mark BIGINT NOT NULL, peak BIGINT NOT NULL, defensive BIGINT NOT NULL, version BIGINT NOT NULL
);
CREATE TABLE sim_orders (
 id TEXT PRIMARY KEY, account TEXT NOT NULL REFERENCES sim_accounts(id), proposal TEXT NOT NULL,
 side TEXT NOT NULL, quantity BIGINT NOT NULL, created TEXT NOT NULL, expiry TEXT NOT NULL,
 status TEXT NOT NULL, checks TEXT NOT NULL, UNIQUE(account,proposal)
);
CREATE TABLE sim_fills (
 order_id TEXT PRIMARY KEY REFERENCES sim_orders(id), price BIGINT NOT NULL, fee BIGINT NOT NULL,
 quantity_delta BIGINT NOT NULL, cash_delta BIGINT NOT NULL, observed TEXT NOT NULL, version BIGINT NOT NULL
);

-- Keep the original fixture-account layout usable by existing callers.
CREATE TABLE sim_risk (
 account TEXT PRIMARY KEY REFERENCES sim_accounts(id), policy TEXT NOT NULL,
 basis_paise BIGINT NOT NULL, last_observed TEXT, halt_reason TEXT
);

CREATE TABLE sim_order_terms (
 order_id TEXT PRIMARY KEY REFERENCES sim_orders(id), approval_mark BIGINT NOT NULL,
 approval_volume BIGINT NOT NULL, approval_policy TEXT NOT NULL, execution_policy TEXT,
 approval_checks TEXT NOT NULL
);

CREATE TABLE sim_events (
 account TEXT NOT NULL REFERENCES sim_accounts(id), event_id TEXT NOT NULL,
 kind TEXT NOT NULL, observed TEXT NOT NULL, recorded TEXT NOT NULL,
 payload TEXT NOT NULL, outcome TEXT NOT NULL, version BIGINT NOT NULL,
 PRIMARY KEY(account,event_id)
);


ALTER TABLE stages ADD COLUMN rowid BIGINT GENERATED ALWAYS AS IDENTITY;
CREATE INDEX stages_by_run ON stages(run_id,rowid);
CREATE FUNCTION require_fixture_account() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM runs WHERE id=NEW.id AND mode='fixture' AND parent_id IS NULL) THEN
        RAISE EXCEPTION 'fixture account requires an isolated fixture root';
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER require_fixture_account BEFORE INSERT ON sim_accounts FOR EACH ROW EXECUTE FUNCTION require_fixture_account();
CREATE FUNCTION close_fixture_orders() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status NOT IN ('queued','running') THEN
        UPDATE sim_orders SET status='cancelled' WHERE account=NEW.id AND status='pending';
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER close_fixture_orders AFTER UPDATE OF status ON runs FOR EACH ROW EXECUTE FUNCTION close_fixture_orders();
CREATE TABLE forecast_revisions (
    seq BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id TEXT NOT NULL UNIQUE REFERENCES runs(id),
    workspace TEXT NOT NULL REFERENCES sessions(id),
    event_id TEXT NOT NULL,
    revision_id TEXT NOT NULL,
    issued_at TEXT NOT NULL,
    UNIQUE(workspace, event_id, revision_id)
);
CREATE INDEX forecast_event_history ON forecast_revisions(workspace,event_id,seq);

CREATE TABLE forecast_outcomes (
    seq BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    forecast_seq BIGINT NOT NULL REFERENCES forecast_revisions(seq),
    workspace TEXT NOT NULL REFERENCES sessions(id),
    event_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    observations TEXT NOT NULL,
    resolution TEXT NOT NULL,
    UNIQUE(workspace, event_id, request_id)
);

CREATE FUNCTION publish_forecast() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE f jsonb;
BEGIN
    IF NEW.status='succeeded' AND NEW.mode='live' AND NEW.parent_id IS NULL THEN
        f := NEW.payload::jsonb #> '{result,forecast}';
        IF f->>'mode'='live' AND f->'performance_eligible'='true'::jsonb AND f->>'status'='pending'
           AND f->>'event_id' IS NOT NULL AND f->>'revision_id' IS NOT NULL
           AND (NEW.updated_at::timestamptz AT TIME ZONE 'Asia/Kolkata')::date < (f->>'expected_maturity')::date THEN
            INSERT INTO forecast_revisions(run_id,workspace,event_id,revision_id,issued_at)
            VALUES(NEW.id,NEW.workspace,f->>'event_id',f->>'revision_id',NEW.updated_at)
            ON CONFLICT(workspace,event_id,revision_id) DO NOTHING;
        END IF;
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER publish_forecast AFTER UPDATE OF status ON runs FOR EACH ROW EXECUTE FUNCTION publish_forecast();
