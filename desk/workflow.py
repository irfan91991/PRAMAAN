"""Frozen comparisons use only the parent snapshot and the explicitly recorded delta."""
import base64
import hashlib
import ipaddress
import subprocess
import sys
import json
from urllib.parse import urlsplit

from . import storage


def validate(kind, text):
    if kind not in {"evidence", "hypothetical", "remove", "pdf", "url"} or not isinstance(text, str) or not text.strip():
        raise ValueError("invalid_challenge")
    if len(text.encode()) > (1_400_000 if kind == "pdf" else 12000):
        raise ValueError("input_too_large")
    if kind == "url":
        parts = urlsplit(text)
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or parts.port not in (None,443):
            raise ValueError("public_https_url_required")
        try:
            ipaddress.ip_address(parts.hostname)
        except ValueError:
            if "." not in parts.hostname or parts.hostname.endswith((".localhost", ".local", ".internal")):
                raise ValueError("public_https_url_required")
        else:
            raise ValueError("ip_literal_prohibited")
    if kind == "pdf":
        try:
            raw = base64.b64decode(text, validate=True)
        except ValueError:
            raise ValueError("invalid_pdf") from None
        if len(raw) > 1_048_576 or not raw.startswith(b"%PDF-"):
            raise ValueError("invalid_pdf")
        info = {"completeness":"unparsed; reader unavailable or document unsupported"}
        try:
            proc = subprocess.run([sys.executable,"-I",str(storage.ROOT / "desk/pdf_reader.py")],
                                  input=raw, capture_output=True, env={}, cwd="/",timeout=5)
            if proc.returncode == 0:
                info = json.loads(proc.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        return dict(kind=kind,text="Submitted PDF",byte_count=len(raw),
                    sha256=hashlib.sha256(raw).hexdigest(),**info)
    return dict(kind=kind, text=text.strip())


def fingerprint(items):
    payload = json.dumps(items, sort_keys=True, allow_nan=False).encode()
    return hashlib.sha256(payload).hexdigest()


def execute(workspace, run):
    from research.engine import analyze
    from sources.provider import collect_detailed, verify_delta, verify_pdf_pages

    if not storage.save(run, "running", "ingestion"):
        return
    parent = storage.get(workspace, run["parent_id"]) if run["parent_id"] else None
    challenge = run.get("challenge")
    scenario = None
    reuse = False
    if parent:
        items = list(parent["items"])
        run["origin_mode"] = parent.get("origin_mode", parent["mode"])
        run["knowledge_cutoff"] = parent["knowledge_cutoff"]
        run["scenario"] = parent.get("scenario")
        scenario = run["scenario"]
        kind, value = challenge["kind"], challenge["text"]
        if kind == "remove":
            items = [i for i in items if i["id"] != value]
            challenge.update(decision="removed_from_comparison", evidence_id=value)
        elif kind == "hypothetical":
            run["scenario"] = scenario = value
            challenge["decision"] = "scenario_premise"
        else:
            match = next((i for i in items if
                          (kind == "evidence" and value == i["text"]) or
                          (kind == "url" and value == i["url"]) or
                          (kind == "pdf" and challenge["sha256"] == i.get("document_sha256"))), None)
            challenge.update(decision="already_in_snapshot" if match else "unverified",
                             evidence_id=match["id"] if match else None)
            delta = [] if match or kind not in {"url","evidence"} else verify_delta(kind,value,items,run["origin_mode"])
            if kind == "pdf" and not match:
                delta = verify_pdf_pages(challenge.get("passages", []), items, run["origin_mode"])
            if delta:
                superseded = {i["supersedes"] for i in delta if i.get("supersedes")}
                items = [i for i in items if i["id"] not in superseded] + delta
                challenge.update(decision="corroborated", evidence_ids=[i["id"] for i in delta], superseded=sorted(superseded))
                run["delta_cutoff"] = max(i["observed_at"] for i in delta)
            reuse = not delta
    else:
        items, run["source_issues"] = collect_detailed(run["mode"])
        run["origin_mode"] = run["mode"]
        run["knowledge_cutoff"] = max((i["observed_at"] for i in items), default=None) if run["mode"] == "fixture" else storage.now()
    run["items"] = items
    run["snapshot_hash"] = fingerprint(items)
    if not storage.save(run, "running", "snapshot_frozen", {"items": len(items), "hash": run["snapshot_hash"]}):
        return
    mode = "hypothetical" if scenario else run["origin_mode"]
    run["result"] = parent["result"].copy() if reuse else analyze(items, mode, scenario)
    if parent:
        run["reused_decision"] = reuse
        run["baseline_revision_id"] = parent["result"].get("forecast", {}).get("revision_id")
        run["forecast_context"] = {"branch": run["mode"], "performance_eligible": False,
                                   "reused_baseline_revision": reuse}
        storage.scope_branch_forecast(run)
        run["changes"] = {} if reuse else {k: {"before": parent["result"].get(k), "after": run["result"].get(k)}
                          for k in ("claims", "judge", "forecast", "risk") if parent["result"].get(k) != run["result"].get(k)}
    if run["mode"] == "fixture":
        from .paper import demo
        demo(run)
    result_status = run["result"].get("status", "degraded")
    status = "succeeded" if result_status in {"ok","succeeded","complete","completed","fixture"} else "degraded"
    storage.save(run, status, "finished", {"result_status":result_status})
