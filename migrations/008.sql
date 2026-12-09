ALTER TABLE runs ADD COLUMN symbol TEXT NOT NULL DEFAULT 'INFY';
CREATE INDEX runs_workspace_instrument ON runs(workspace,symbol,created_at);
PRAGMA user_version=8;
