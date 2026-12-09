CREATE TABLE forecast_revisions (
    seq INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL UNIQUE REFERENCES runs(id),
    workspace TEXT NOT NULL REFERENCES sessions(id),
    event_id TEXT NOT NULL,
    revision_id TEXT NOT NULL,
    issued_at TEXT NOT NULL,
    UNIQUE(workspace, event_id, revision_id)
);
CREATE INDEX forecast_event_history ON forecast_revisions(workspace,event_id,seq);

-- Use the terminal publication time. A replay or a post-maturity reconstruction
-- cannot become a prospective entry, even in a database from an older release.
CREATE VIEW issued_live_runs AS
SELECT id AS run_id, workspace, payload ->> '$.result.forecast.event_id' AS event_id,
       payload ->> '$.result.forecast.revision_id' AS revision_id, updated_at AS issued_at
FROM runs
WHERE mode='live' AND parent_id IS NULL AND status='succeeded'
  AND payload ->> '$.result.forecast.mode'='live'
  AND json_type(payload,'$.result.forecast.performance_eligible')='true'
  AND payload ->> '$.result.forecast.status'='pending'
  AND json_type(payload,'$.result.forecast.event_id')='text'
  AND json_type(payload,'$.result.forecast.revision_id')='text'
  AND date(updated_at,'+5 hours','+30 minutes') < date(payload ->> '$.result.forecast.expected_maturity');

INSERT INTO forecast_revisions(run_id,workspace,event_id,revision_id,issued_at)
SELECT * FROM issued_live_runs ORDER BY issued_at,run_id
ON CONFLICT(workspace,event_id,revision_id) DO NOTHING;

CREATE TRIGGER publish_forecast AFTER UPDATE OF status ON runs
WHEN NEW.status='succeeded' AND NEW.mode='live' AND NEW.parent_id IS NULL
BEGIN
    INSERT INTO forecast_revisions(run_id,workspace,event_id,revision_id,issued_at)
    SELECT * FROM issued_live_runs WHERE run_id=NEW.id
    ON CONFLICT(workspace,event_id,revision_id) DO NOTHING;
END;

CREATE TABLE forecast_outcomes (
    seq INTEGER PRIMARY KEY,
    forecast_seq INTEGER NOT NULL REFERENCES forecast_revisions(seq),
    workspace TEXT NOT NULL REFERENCES sessions(id),
    event_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    observations TEXT NOT NULL,
    resolution TEXT NOT NULL,
    UNIQUE(workspace, event_id, request_id)
);
PRAGMA user_version=5;
