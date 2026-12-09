import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def database():
    if os.getenv("DESK_DATABASE_URL") and not os.getenv("DESK_DB"):
        from .postgres import connect
        with connect(os.environ["DESK_DATABASE_URL"]) as connection:
            yield connection
        return
    path = Path(os.environ.get("DESK_DB", ".state/desk.sqlite"))
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def migrate():
    if os.getenv("DESK_DATABASE_URL") and not os.getenv("DESK_DB"):
        from .postgres import migrate as migrate_postgres
        migrate_postgres(os.environ["DESK_DATABASE_URL"])
        return
    with database() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        for file in sorted((ROOT / "migrations").glob("*.sql")):
            if int(file.stem) > version:
                statement = ""
                for line in file.read_text().splitlines(keepends=True):
                    statement += line
                    if sqlite3.complete_statement(statement):
                        db.execute(statement)
                        statement = ""
                if statement.strip():
                    raise ValueError(f"Incomplete migration {file.name}")


def session(cookie, create_new=True):
    with database() as db:
        if cookie and db.execute("SELECT 1 FROM sessions WHERE id=?", (cookie,)).fetchone():
            return cookie
        if not create_new:
            return None
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT count(*) FROM sessions").fetchone()[0] >= 5000:
            raise ValueError("capacity_reached")
        key = secrets.token_urlsafe(32)
        db.execute("INSERT INTO sessions VALUES (?,?)", (key, now()))
        db.execute("INSERT INTO accounts VALUES (?,100000000,0,100000000)", (key,))
        return key


def create(workspace, mode, parent_id=None, challenge=None, *, symbol="INFY"):
    run = dict(id=secrets.token_hex(16), mode=mode, parent_id=parent_id, challenge=challenge,
               created_at=now(), items=[], result={})
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        count = db.execute("SELECT count(*) FROM runs WHERE workspace=? AND created_at>=?",
                           (workspace, now()[:10])).fetchone()[0]
        total = db.execute("SELECT count(*) FROM runs WHERE created_at>=?", (now()[:10],)).fetchone()[0]
        if total >= 1500:
            raise ValueError("capacity_reached")
        if count >= 100:
            raise ValueError("daily_run_limit")
        if parent_id:
            parent = db.execute("SELECT symbol FROM runs WHERE id=? AND workspace=?", (parent_id, workspace)).fetchone()
            if parent is None:
                raise KeyError("run_not_found")
            symbol = parent["symbol"]
        run["symbol"] = symbol
        db.execute("INSERT INTO runs(id,workspace,parent_id,mode,status,created_at,updated_at,payload,symbol) "
                   "VALUES(?,?,?,?,?,?,?,?,?)",
                   (run["id"], workspace, parent_id, mode, "queued", run["created_at"], now(), json.dumps(run), symbol))
    return run


def save(run, status, stage, details=None):
    with database() as db:
        forecast = run["result"].get("forecast", {})
        if (status == "succeeded" and run["mode"] == "live" and not run.get("parent_id")
                and forecast.get("performance_eligible") and forecast.get("expected_maturity")):
            from zoneinfo import ZoneInfo
            from research.evaluation import scoreboard
            from research.forecast import withheld
            db.execute("BEGIN IMMEDIATE")
            previous = db.execute("SELECT r.payload FROM forecast_revisions f JOIN runs r ON r.id=f.run_id "
                                  "JOIN runs current_run ON current_run.workspace=f.workspace WHERE current_run.id=? "
                                  "AND f.event_id=? ORDER BY f.seq DESC LIMIT 1",
                                  (run["id"], forecast["event_id"])).fetchone()
            prior = json.loads(previous[0])["result"]["forecast"] if previous else forecast
            today = datetime.fromisoformat(now()).astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat()
            if today >= min(prior["expected_maturity"], forecast["expected_maturity"]):
                reason = "The event has reached its maturity session. A fresh reference session is required."
                run["result"].update(forecast=withheld(reason), scoreboard=scoreboard([]), status="degraded",
                                     risk={"action":"NO_ACTION","reason":reason})
                status = "degraded"
                details = dict(details or {}, result_status=status)
        changed = db.execute("UPDATE runs SET payload=?,status=?,updated_at=? WHERE id=? AND status IN ('running','queued')",
                             (json.dumps(run, allow_nan=False), status, now(), run["id"])).rowcount
        if changed:
            db.execute("INSERT INTO stages VALUES(?,?,?,?)", (run["id"], stage, now(), json.dumps(details or {})))
        return changed


def scope_branch_forecast(run):
    """Project frozen decisions into their branch, including snapshots saved by older builds."""
    if not run.get("parent_id") or not run["result"].get("forecast"):
        return
    from research.evaluation import scoreboard
    result = run["result"]
    result["forecast"] = dict(result["forecast"], mode=run["mode"], performance_eligible=False)
    result["scoreboard"] = scoreboard([result["forecast"]])


def get(workspace, run_id):
    with database() as db:
        row = db.execute("SELECT payload,status,symbol FROM runs WHERE workspace=? AND id=?", (workspace, run_id)).fetchone()
        if row is None:
            raise KeyError("run_not_found")
        run = json.loads(row["payload"])
        run["symbol"] = row["symbol"]
        scope_branch_forecast(run)
        run["status"] = row["status"]
        run["stages"] = [dict(r) for r in db.execute("SELECT stage,time,details FROM stages WHERE run_id=? ORDER BY rowid", (run_id,))]
        return run


def history(workspace):
    with database() as db:
        return [dict(r) for r in db.execute("SELECT id,mode,status,created_at,symbol FROM runs "
                                           "WHERE workspace=? ORDER BY created_at DESC LIMIT 25", (workspace,))]


def portfolio(workspace):
    from .live_paper import snapshot
    return snapshot(workspace)
