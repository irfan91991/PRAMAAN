"""Track annual outlooks against later comparable observations from live runs."""
import json
from datetime import datetime
from decimal import Decimal, InvalidOperation

from . import storage


def comparison_key(symbol, record, start, end):
    metric = record.get("metric") or ""
    label = record.get("metric_label") or metric.replace("_", " ").capitalize()
    return (symbol, metric, label, record.get("basis"), record.get("unit"), record.get("currency"), start, end)


def review(workspace):
    with storage.database() as db:
        rows = db.execute("SELECT payload FROM runs WHERE workspace=? AND mode='live' AND parent_id IS NULL "
                          "AND status IN ('succeeded','degraded') ORDER BY created_at DESC,id DESC LIMIT 150",
                          (workspace,)).fetchall()

    now = datetime.fromisoformat(storage.now())
    observations = {}
    tracked = {}
    newest = {}
    for row in rows:
        run = json.loads(row[0])
        symbol = run.get("symbol", "INFY")
        seen = {}
        for record in run.get("items", []):
            end = record.get("period_end")
            if record.get("kind") != "filing" or record.get("fixture") is not False or not end:
                continue
            if record.get("symbol", "INFY") != symbol or record.get("observed_at", "")[:10] < end:
                continue
            observed = datetime.fromisoformat(record["observed_at"])
            if observed > now:
                continue
            key = comparison_key(symbol, record, record.get("period_start"), end)
            seen.setdefault(key, []).append(record)
        for key, matches in seen.items():
            if len(matches) != 1:
                continue
            record = matches[0]
            prior = observations.get(key)
            if not prior or datetime.fromisoformat(record["observed_at"]) > datetime.fromisoformat(prior[0]["observed_at"]):
                observations[key] = (record, run["id"])
        outlook = run.get("result", {}).get("filing_outlook")
        if outlook:
            newest.setdefault(symbol, outlook["event_id"])
            # The rows are newest first. Retain the earliest available publication for each event.
            tracked[outlook["event_id"]] = dict(outlook, run_id=run["id"], issued_at=run["created_at"])

    results = []
    for event_id, outlook in tracked.items():
        key = comparison_key(outlook["symbol"], outlook, outlook["target_start"], outlook["target_end"])
        entry = observations.get(key)
        if not entry:
            continue
        record, run_id = entry
        if datetime.fromisoformat(record["observed_at"]) <= datetime.fromisoformat(outlook["issued_at"]):
            continue
        try:
            actual = Decimal(str(record.get("value")))
            if not actual.is_finite():
                continue
        except (InvalidOperation, ValueError):
            continue
        results.append(dict(outlook, outcome_run_id=run_id, actual_value=str(actual),
                            observed_at=record["observed_at"], outcome_evidence_id=record["id"]))
    resolved = {outlook["event_id"] for outlook in results}
    return dict(watching=[tracked[event] for event in newest.values() if event not in resolved], resolved=results[:25])
