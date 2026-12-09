"""Consume operator-supplied paper observations for prospective forecast commitments."""
from datetime import datetime, timedelta, timezone

from . import live_paper, storage


def advance(cursor=0, batch=12):
    # Pending orders always get revisited for expiry. New work is limited to
    # the most recent published decision per workspace in the last week.
    cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
    with storage.database() as db:
        rows = db.execute(
            "SELECT f.seq,f.run_id FROM forecast_revisions f JOIN runs r ON r.id=f.run_id AND r.symbol='INFY' "
            "LEFT JOIN live_orders o ON o.workspace=f.workspace AND o.revision=f.revision_id "
            "WHERE f.seq>? AND (o.status='pending' OR (o.id IS NULL AND f.issued_at>=? "
            "AND NOT EXISTS(SELECT 1 FROM forecast_revisions later JOIN runs r2 ON r2.id=later.run_id "
            "WHERE later.workspace=f.workspace AND later.seq>f.seq AND r2.symbol='INFY'))) ORDER BY f.seq LIMIT ?",
            (cursor, cutoff, batch)).fetchall()
    for row in rows:
        try:
            live_paper.process(row["run_id"])
        except (ValueError, OSError, KeyError, TypeError, ArithmeticError):
            # A missing grant or incomplete observation can recover on the next
            # delivery. The order and cash stay intact in the rolled-back transaction.
            continue
    return rows[-1]["seq"] if len(rows) == batch else 0


def refresh_marks(cursor="", batch=12):
    with storage.database() as db:
        rows = db.execute("SELECT workspace FROM live_books WHERE quantity>0 AND halt_reason IS NULL "
                          "AND workspace>? ORDER BY workspace LIMIT ?", (cursor, batch)).fetchall()
    for row in rows:
        try:
            live_paper.mark(row["workspace"])
        except (ValueError, OSError, KeyError, TypeError, ArithmeticError):
            continue
    return rows[-1]["workspace"] if len(rows) == batch else ""


def watch(stopped):
    cursor = 0
    mark_cursor = ""
    while not stopped.is_set():
        try:
            cursor = advance(cursor)
            mark_cursor = refresh_marks(mark_cursor)
        except Exception:
            print("Paper execution database unavailable; retrying on the next observation check", flush=True)
        stopped.wait(10)
