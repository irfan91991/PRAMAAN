"""Single-process coordinator with bounded, independently terminable research workers."""
import json
import multiprocessing
import os
import re
from urllib.parse import parse_qs
import threading
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import storage, workflow, paper

slots = threading.BoundedSemaphore(4)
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


def start(workspace, mode, parent=None, challenge=None):
    if not slots.acquire(blocking=False):
        raise ValueError("capacity_reached")
    try:
        run = storage.create(workspace, mode, parent, challenge)
        process = multiprocessing.get_context("spawn").Process(target=worker, args=(workspace, run))
        with lock:
            try:
                process.start()
            except (OSError, RuntimeError):
                storage.save(run, "failed", "worker_start_failed")
                raise
            workers[run["id"]] = process
        process.join(180)
        if process.is_alive():
            process.kill()
            process.join()
            storage.save(storage.get(workspace, run["id"]), "timed_out", "deadline")
        elif process.exitcode:
            storage.save(storage.get(workspace, run["id"]), "failed", "worker_exit")
        return storage.get(workspace, run["id"])
    finally:
        with lock:
            if 'run' in locals():
                workers.pop(run["id"], None)
        slots.release()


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
        self.wfile.write(body)

    def dispatch(self, post=False):
        path = urlsplit(self.path).path
        if not post and path in ("/","/index.html","/style.css","/app.js"):
            filename = "index.html" if path == "/" else path[1:]
            mime = {"html":"text/html; charset=utf-8","css":"text/css","js":"text/javascript"}[filename.split(".")[-1]]
            return self.respond(200, (storage.ROOT / "ui" / filename).read_bytes(), mime)
        if not post and path == "/health":
            return self.respond(200, {"process":"up"})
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
            return self.respond(200, {"company":"Infosys", "symbol":"INFY", "runs":storage.history(self.workspace),
                                      "scope":"single-company preview", "live_readiness":"unverified"})
        if not post and path == "/api/portfolio":
            run_id = parse_qs(urlsplit(self.path).query).get("run_id", [None])[0]
            return self.respond(200, paper.snapshot(self.workspace, run_id) if run_id else storage.portfolio(self.workspace))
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
            if path == "/api/runs" and body.get("mode") in ("fixture","live"):
                return self.respond(201, start(self.workspace, body["mode"]))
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
                return self.respond(201, start(self.workspace, mode, base["id"], c))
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

    def do_POST(self):
        self.handle_method(True)


def serve():
    storage.migrate()
    with storage.database() as db:
        db.execute("UPDATE runs SET status='failed',updated_at=? WHERE status IN ('queued','running')", (storage.now(),))
    server = ThreadingHTTPServer((os.getenv("DESK_HOST","127.0.0.1"),int(os.getenv("PORT","8787"))), Handler)
    print(f"PRAMAAN listening on http://{server.server_address[0]}:{server.server_port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    serve()
