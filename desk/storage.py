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
    with database() as db:
        db.execute("PRAGMA journal_mode=WAL")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        for file in sorted((ROOT / "migrations").glob("*.sql")):
            if int(file.stem) > version:
                db.executescript("BEGIN IMMEDIATE;\n" + file.read_text() + "\nCOMMIT;")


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


def create(workspace, mode, parent_id=None, challenge=None):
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
        db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?)",
                   (run["id"], workspace, parent_id, mode, "queued", run["created_at"], now(), json.dumps(run)))
    return run


def save(run, status, stage, details=None):
    with database() as db:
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
        row = db.execute("SELECT payload,status FROM runs WHERE workspace=? AND id=?", (workspace, run_id)).fetchone()
        if row is None:
            raise KeyError("run_not_found")
        run = json.loads(row["payload"])
        scope_branch_forecast(run)
        run["status"] = row["status"]
        run["stages"] = [dict(r) for r in db.execute("SELECT stage,time,details FROM stages WHERE run_id=? ORDER BY rowid", (run_id,))]
        return run


def history(workspace):
    with database() as db:
        return [dict(r) for r in db.execute("SELECT id,mode,status,created_at FROM runs WHERE workspace=? ORDER BY created_at DESC LIMIT 25", (workspace,))]


def portfolio(workspace):
    with database() as db:
        account = db.execute("SELECT cash_paise, version FROM accounts WHERE workspace=?", (workspace,)).fetchone()
    return dict(cash_inr=account[0] / 100, version=account[1], orders=[], positions=[],
                status="Awaiting eligible live evidence", mode="live")
