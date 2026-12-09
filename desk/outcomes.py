"""Append verified maturity observations from an operator-controlled import."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from research.evaluation import resolve, scoreboard
from research.forecast import identifier
from . import config, storage


def review(workspace, event_id=None):
    with storage.database() as db:
        rows = db.execute("SELECT f.*, r.payload FROM forecast_revisions f JOIN runs r ON r.id=f.run_id "
                          "WHERE f.workspace=? ORDER BY f.seq", (workspace,))
        forecasts, revisions = [], []
        prior = {}
        for row in rows:
            run = json.loads(row["payload"])
            forecast = run["result"]["forecast"]
            forecasts.append(forecast)
            event = row["event_id"]
            if event == event_id:
                revisions.append(dict(revision_id=row["revision_id"], prior_revision=prior.get(event),
                                      issued_at=row["issued_at"], knowledge_cutoff=run.get("knowledge_cutoff"),
                                      run_id=row["run_id"], expected_maturity=forecast["expected_maturity"]))
            prior[event] = row["revision_id"]
        outcomes = [json.loads(row[0]) for row in db.execute(
            "SELECT resolution FROM forecast_outcomes WHERE workspace=? ORDER BY seq", (workspace,))]
    return dict(scoreboard=scoreboard(forecasts, outcomes), revisions=revisions,
                resolutions=[row for row in outcomes if row["event_id"] == event_id])


def record(run_id, observations):
    stock, benchmark = observations["stock"], observations["benchmark"]
    reason = observations.get("correction_reason")
    predecessor = observations.get("previous_id")
    encoded = json.dumps(observations, allow_nan=False, sort_keys=True)
    if len(encoded.encode()) > 32_768:
        raise ValueError("Outcome observations exceed the import limit")
    with storage.database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT f.workspace,f.event_id FROM forecast_revisions f WHERE f.run_id=?",
                         (run_id,)).fetchone()
        if row is None:
            raise ValueError("Expected a published prospective forecast run")
        workspace, event_id = row["workspace"], row["event_id"]
        versions = db.execute("SELECT f.seq,r.payload FROM forecast_revisions f JOIN runs r ON r.id=f.run_id "
                              "WHERE f.workspace=? AND f.event_id=? ORDER BY f.seq", (workspace,event_id)).fetchall()
        first = json.loads(versions[0]["payload"])["result"]["forecast"]
        latest = json.loads(versions[-1]["payload"])["result"]["forecast"]
        request_id = identifier(versions[-1]["seq"], observations)
        retry = db.execute("SELECT resolution FROM forecast_outcomes WHERE workspace=? AND event_id=? AND request_id=?",
                           (workspace,event_id,request_id)).fetchone()
        if retry:
            return json.loads(retry[0])
        previous = [json.loads(r[0]) for r in db.execute(
            "SELECT resolution FROM forecast_outcomes WHERE workspace=? AND event_id=? ORDER BY seq", (workspace,event_id))]
        if predecessor != (previous[-1]["id"] if previous else None):
            raise ValueError("Outcome history changed; review the latest resolution before correcting it")
        if previous and (not isinstance(reason, str) or not reason.strip()):
            raise ValueError("A correction requires a reason")
        # Allow imports after the maturity day has ended in exchange time, including
        # special sessions; the first issue's prices and probability remain frozen.
        instant = datetime.fromisoformat(storage.now())
        maturity = latest["expected_maturity"]
        if instant.astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat() <= maturity:
            raise ValueError("Maturity session has not ended")
        for observation in (stock, benchmark):
            if observation is None:
                continue
            link = urlsplit(observation["source_url"])
            available = datetime.fromisoformat(observation["as_of"])
            if link.scheme != "https" or not link.hostname or not observation["locator"].strip():
                raise ValueError("An official source URL and locator are required")
            if available.tzinfo is None or available > instant:
                raise ValueError("Observation availability must be known and in the past")
        reference = first["reference"].copy()
        if latest["reference"].get("maturity_close_at"):
            reference["maturity_close_at"] = latest["reference"]["maturity_close_at"]
        result = resolve(dict(first, reference=reference, expected_maturity=maturity), stock, benchmark, previous, reason)
        result.update(recorded_at=instant.isoformat(), maturity=maturity, first_revision=first["revision_id"],
                      calendar_revision=latest["revision_id"], observations=observations)
        db.execute("INSERT INTO forecast_outcomes(forecast_seq,workspace,event_id,request_id,recorded_at,observations,resolution) "
                   "VALUES(?,?,?,?,?,?,?)", (versions[-1]["seq"], workspace, event_id, request_id,
                                            result["recorded_at"], encoded, json.dumps(result, allow_nan=False)))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    config.load()
    storage.migrate()
    with args.observations.open("rb") as source:
        raw = source.read(32_769)
    if len(raw) > 32_768:
        parser.error("Observation file exceeds 32 KiB")
    try:
        print(json.dumps(record(args.run_id, json.loads(raw)), indent=2))
    except (ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
