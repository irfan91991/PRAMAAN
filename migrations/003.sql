-- Terminal runs cannot execute an outstanding fixture order. Repair older snapshots
-- and enforce the same rule for worker exits, explicit cancellation and startup recovery.
UPDATE sim_orders SET status='cancelled'
WHERE status='pending' AND account IN (
    SELECT id FROM runs WHERE status NOT IN ('queued','running')
);

CREATE TRIGGER close_fixture_orders AFTER UPDATE OF status ON runs
WHEN NEW.status NOT IN ('queued','running')
BEGIN
    UPDATE sim_orders SET status='cancelled' WHERE account=NEW.id AND status='pending';
END;

PRAGMA user_version=3;
