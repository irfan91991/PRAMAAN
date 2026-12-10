"""Single-process coordinator with bounded, independently terminable research workers."""
import json
import multiprocessing
import os
import re
from urllib.parse import parse_qs
import threading
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import storage, workflow, paper

slots = threading.BoundedSemaphore(int(os.getenv("DESK_WORKERS", "4")))
lock = threading.Lock()
workers = {}


def worker(workspace, run):
    try:
        workflow.execute(workspace, run)
    except Exception as exc:
        # Provider messages can contain credentials or document content.
        run = storage.get(workspace, run["id"])
        run["error"] = {"code": "stage_unavailable", "type": type(exc).__name__}
        storage.save(run, "degraded" if run.get("items") else "failed", "failed", run["error"])


def supervise(workspace, run, process):
    try:
        process.join(180)
        if process.is_alive():
            process.kill()
            process.join()
            storage.save(storage.get(workspace, run["id"]), "timed_out", "deadline")
        elif process.exitcode:
            storage.save(storage.get(workspace, run["id"]), "failed", "worker_exit")
    finally:
        with lock:
            workers.pop(run["id"], None)
        process.close()
        slots.release()


def start(workspace, mode, parent=None, challenge=None, *, background=False, symbol="INFY"):
    if not slots.acquire(blocking=False):
        raise ValueError("capacity_reached")
    try:
        run = storage.create(workspace, mode, parent, challenge, symbol=symbol)
        process = multiprocessing.get_context("spawn").Process(target=worker, args=(workspace, run))
        with lock:
            process.start()
            workers[run["id"]] = process
        if background:
            threading.Thread(target=supervise, args=(workspace, run, process), daemon=True).start()
    except Exception:
        try:
            if "run" in locals():
                with lock:
                    started = workers.pop(run["id"], None)
                if started:
                    started.kill()
                    started.join()
                    started.close()
                storage.save(run, "failed", "worker_start_failed")
        finally:
            slots.release()
        raise
    if background:
        return dict(run, status="queued")
    supervise(workspace, run, process)
    return storage.get(workspace, run["id"])


def instruments():
    from sources.company_filings import COMPANIES, SURVEY_ROWS

    return [dict(id=f"XNSE:{symbol}:EQ", symbol=symbol, name=company["name"],
                 sector=company["sector"], exchange="XNSE", currency="INR", isin=company.get("isin"),
                 coverage=["FY2025 government survey", "news and sentiment where covered"] if symbol in SURVEY_ROWS
                 else ["FY2026 annual financials", "news and sentiment where covered"],
                 fixture_available=True,
                 live_paper_supported=(symbol == "INFY")) for symbol, company in COMPANIES.items()]


def live_dependencies():
    from research.model import Model, ModelUnavailable
    from sources.market import collect_reference, MarketUnavailable

    try:
        Model()
        model = "configured; connectivity checked during a live run"
    except ModelUnavailable:
        model = "unconfigured"
    try:
        records = collect_reference()
        market = {"status": "available", "reference_session": records[0]["session"]}
    except MarketUnavailable:
        market = {"status": "unavailable"}
    return {"model": model, "market_reference": market}


class Handler(BaseHTTPRequestHandler):
    server_version = "PRAMAAN"
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, fmt, *args):
        pass

    def respond(self, status, value, mime="application/json"):
        body = json.dumps(value, allow_nan=False).encode() if mime == "application/json" else value
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if getattr(self, "new_session", False):
            secure = "; Secure" if os.getenv("COOKIE_SECURE") == "1" else ""
            self.send_header("Set-Cookie", f"desk={self.workspace}; HttpOnly; SameSite=Strict; Path=/{secure}")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def dispatch(self, post=False):
        path = urlsplit(self.path).path
        if not post and path == "/favicon.ico":
            return self.respond(200, (storage.ROOT / "ui/assets/favicon.ico").read_bytes(), "image/x-icon")
        assets = {
            "/assets/instrument-sans.woff2": "font/woff2",
            "/assets/fahkwang-semibold.woff2": "font/woff2",
        }
        if not post and path in assets:
            return self.respond(200, (storage.ROOT / "ui" / path[1:]).read_bytes(), assets[path])
        if not post and path in ("/","/index.html","/style.css","/app.js"):
            filename = "index.html" if path == "/" else path[1:]
            mime = {"html":"text/html; charset=utf-8","css":"text/css","js":"text/javascript"}[filename.split(".")[-1]]
            return self.respond(200, (storage.ROOT / "ui" / filename).read_bytes(), mime)
        if not post and path == "/health":
            return self.respond(200, {"process":"up"})
        if not post and path == "/ready":
            try:
                with storage.database() as db:
                    db.execute("SELECT 1 FROM forecast_revisions LIMIT 1").fetchone()
            except Exception:
                return self.respond(503, {"database":"unavailable"})
            return self.respond(200, {"database":"ready", "live_dependencies":live_dependencies()})
        if not post and path == "/api/instruments":
            return self.respond(200, {"instruments": instruments()})
        jar = SimpleCookie()
        jar.load(self.headers.get("Cookie", ""))
        cookie = jar["desk"].value if "desk" in jar else None
        if post:
            origin = self.headers.get("Origin")
            if (origin and urlsplit(origin).netloc != self.headers.get("Host")) or self.headers.get("Sec-Fetch-Site") == "cross-site":
                return self.respond(403, {"error":"cross_site_request"})
            if self.headers.get_content_type() != "application/json":
                return self.respond(415, {"error":"json_required"})
            if not cookie:
                return self.respond(401, {"error":"session_required"})
        self.workspace = storage.session(cookie, create_new=not post and path == "/api/status")
        if self.workspace is None:
            return self.respond(401, {"error":"session_required"})
        self.new_session = self.workspace != cookie
        if post and self.new_session:
            return self.respond(401, {"error":"session_required"})
        if not post and path == "/api/status":
            return self.respond(200, {"company":"Infosys", "symbol":"INFY", "instruments":instruments(),
                                      "runs":storage.history(self.workspace), "live_readiness":"unverified",
                                      "dependencies":live_dependencies()})
        if not post and path == "/api/portfolio":
            run_id = parse_qs(urlsplit(self.path).query).get("run_id", [None])[0]
            return self.respond(200, paper.snapshot(self.workspace, run_id) if run_id else storage.portfolio(self.workspace))
        if not post and path == "/api/forecasts":
            from .outcomes import review
            event_id = parse_qs(urlsplit(self.path).query).get("event", [None])[0]
            return self.respond(200, review(self.workspace, event_id))
        if not post and path == "/api/filing-watch":
            from .filing_watch import review
            return self.respond(200, review(self.workspace))
        match = re.fullmatch(r"/api/runs/([0-9a-f]{32})(?:/(challenge|cancel))?", path)
        if not post and match and not match[2]:
            return self.respond(200, storage.get(self.workspace, match[1]))
        if post:
            length = int(self.headers.get("Content-Length","0"))
            if length < 1 or length > 1_410_000:
                return self.respond(413, {"error":"invalid_body_size"})
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("object_required")
            background = self.headers.get("Prefer", "").lower() == "respond-async"
            if path == "/api/runs" and body.get("mode") in ("fixture","live"):
                mode, symbol = body["mode"], body.get("symbol", "INFY")
                from sources.company_filings import COMPANIES
                if not isinstance(symbol, str) or symbol not in COMPANIES:
                    return self.respond(400, {"error": "unsupported_instrument"})
                return self.respond(202 if background else 201,
                                    start(self.workspace, mode, background=background, symbol=symbol))
            if match and match[2]:
                base = storage.get(self.workspace, match[1])
                if match[2] == "cancel":
                    storage.save(base, "cancelled", "cancelled")
                    with lock:
                        proc = workers.get(base["id"])
                        if proc and proc.is_alive():
                            proc.terminate()
                    return self.respond(200, storage.get(self.workspace, base["id"]))
                if base["status"] not in ("succeeded","degraded") or not base.get("result"):
                    raise ValueError("baseline_unavailable")
                c = workflow.validate(body.get("kind"), body.get("text"))
                if c["kind"] == "remove" and not any(i["id"] == c["text"] for i in base["items"]):
                    raise ValueError("unknown_evidence_id")
                mode = "hypothetical" if c["kind"] == "hypothetical" or base.get("scenario") else "replay"
                return self.respond(202 if background else 201, start(self.workspace, mode, base["id"], c, background=background))
        self.respond(404, {"error":"not_found"})

    def handle_method(self, post):
        try:
            self.dispatch(post)
        except KeyError:
            self.respond(404, {"error":"not_found"})
        except (ValueError, TypeError, RecursionError) as exc:
            allowed = {"daily_run_limit","capacity_reached","invalid_challenge","input_too_large","invalid_pdf",
                       "public_https_url_required","ip_literal_prohibited","unknown_evidence_id","baseline_unavailable"}
            code = str(exc) if str(exc) in allowed else "invalid_input"
            self.respond(429 if code in ("daily_run_limit","capacity_reached") else 400, {"error":code})
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        except Exception:
            self.respond(500, {"error":"internal_error"})

    def do_GET(self):
        self.handle_method(False)

    def do_HEAD(self):
        self.handle_method(False)

    def do_POST(self):
        self.handle_method(True)


def recover_interrupted_runs(shared_database=False):
    # Recover only validated results. Earlier stages may contain partial provider
    # responses and lack the complete inputs required to replay them faithfully.
    ready = []
    with storage.database() as db:
        db.execute("BEGIN IMMEDIATE")
        sql = "SELECT id,payload,updated_at FROM runs WHERE status IN ('queued','running')"
        params = ()
        if shared_database:
            sql += " AND updated_at<?"
            params = ((datetime.now(timezone.utc) - timedelta(seconds=210)).isoformat(),)
        for row in db.execute(sql, params).fetchall():
            stage = db.execute("SELECT stage FROM stages WHERE run_id=? ORDER BY rowid DESC LIMIT 1",
                               (row["id"],)).fetchone()
            if stage and stage[0] in ("analysis_validated", "resuming_validated_analysis"):
                status, event = "running", "resuming_validated_analysis"
            else:
                status, event = "failed", "interrupted_before_checkpoint"
            stamp = storage.now()
            claimed = db.execute("UPDATE runs SET status=?,updated_at=? WHERE id=? AND updated_at=? "
                                 "AND status IN ('queued','running')", (status, stamp, row["id"], row["updated_at"]))
            if not claimed.rowcount:
                continue
            if status == "running":
                ready.append(json.loads(row["payload"]))
            db.execute("INSERT INTO stages(run_id,stage,time,details) VALUES(?,?,?,?)",
                       (row["id"], event, stamp, "{}"))
    for run in ready:
        try:
            workflow.finish_validated(run)
        except Exception as exc:
            run["error"] = {"code": "checkpoint_finalization_failed", "type": type(exc).__name__}
            storage.save(run, "failed", "failed", run["error"])


def serve():
    storage.migrate()
    shared = bool(os.getenv("DESK_DATABASE_URL") and not os.getenv("DESK_DB"))
    recover_interrupted_runs(shared)
    server = ThreadingHTTPServer((os.getenv("DESK_HOST","127.0.0.1"),int(os.getenv("PORT","8787"))), Handler)
    stopped = threading.Event()
    if os.getenv("PRAMAAN_PAPER_AUTOPROCESS") == "1":
        from .paper_worker import watch
        threading.Thread(target=watch, args=(stopped,), daemon=True).start()
    if shared:
        def recover():
            while not stopped.wait(30):
                try:
                    recover_interrupted_runs(True)
                except Exception:
                    print("Database recovery check unavailable", flush=True)
        threading.Thread(target=recover, daemon=True).start()
    print(f"PRAMAAN listening on http://{server.server_address[0]}:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    finally:
        stopped.set()
        server.server_close()


if __name__ == "__main__":
    serve()
