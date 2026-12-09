"""Frozen comparisons use only the parent snapshot and the explicitly recorded delta."""
import base64
import hashlib
import ipaddress
import os
import subprocess
import sys
import json
import threading
from datetime import datetime, time, timedelta, timezone
from http.client import HTTPException
from urllib.parse import urlsplit

from . import filing_challenge, storage

pdf_readers = threading.BoundedSemaphore(max(1, min(2, int(os.getenv("DESK_PDF_WORKERS", "2")))))
pdf_wall_seconds = max(1, min(40, int(os.getenv("DESK_PDF_TIMEOUT", "5"))))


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
        if not pdf_readers.acquire(blocking=False):
            raise ValueError("capacity_reached")
        try:
            proc = subprocess.run([sys.executable,"-I",str(storage.ROOT / "desk/pdf_reader.py")],
                                  input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  env={"OMP_THREAD_LIMIT":"1"}, cwd="/",timeout=pdf_wall_seconds)
            if proc.returncode == 0:
                info = json.loads(proc.stdout)
        except subprocess.TimeoutExpired:
            info["completeness"] = "unparsed; PDF reader deadline exceeded"
        except (OSError, ValueError):
            pass
        finally:
            pdf_readers.release()
        return dict(kind=kind,text="Submitted PDF",byte_count=len(raw),
                    sha256=hashlib.sha256(raw).hexdigest(),**info)
    return dict(kind=kind, text=text.strip())


def fingerprint(items):
    payload = json.dumps(items, sort_keys=True, allow_nan=False).encode()
    return hashlib.sha256(payload).hexdigest()


def material_fingerprint(items, origin, scenario, versions, symbol="INFY"):
    """Identify the effective decision inputs independently of retrieval order and clock."""
    observations = [{k: v for k, v in row.items() if k != "retrieved_at"} for row in items]
    return fingerprint({"version": 1, "origin": origin, "scenario": scenario,
                        **({"symbol":symbol} if symbol != "INFY" else {}),
                        "methods": versions, "observations": sorted(fingerprint(row) for row in observations)})


def duplicate_bulletins(items, parent):
    """Keep copies inspectable, counting a publisher's repeated passage once."""
    # Prefer a retained representative in a frozen comparison. Newly discovered
    # copies cannot change a decision by replacing an otherwise identical source.
    old_ids = {row["id"] for row in parent.get("items", [])} - set(parent.get("duplicate_news", {}))
    groups = {}
    for row in items:
        if row["kind"] == "news" and row.get("publisher") and row.get("text"):
            key = (row["publisher"], " ".join(row["text"].split()).casefold())
            groups.setdefault(key, []).append(row)
    duplicates = {}
    for group in groups.values():
        first = min(group, key=lambda row: (row["id"] not in old_ids, row["observed_at"], row["id"]))
        for row in group:
            if row["id"] != first["id"]:
                duplicates[row["id"]] = first["id"]
    return duplicates


def method_versions(result, calculation_default=None):
    forecast = result.get("forecast", {})
    validated = [call for call in result.get("model_calls", []) if call.get("status") == "validated" and call.get("model")]
    return {
        "prompt_version": result.get("prompt_version"),
        "model": result.get("model_status"),
        "model_versions": sorted({f"{call['provider']}/{call['model']}" for call in validated if call.get("provider")}),
        "calculation_version": forecast.get("calculation_version", calculation_default),
        "risk_policy_version": result.get("risk", {}).get("policy_version"),
    }


def source_time(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("source_time_without_offset")
    return stamp


def comparison_clock(run):
    if run["origin_mode"] != "fixture":
        return source_time(storage.now())
    # Synthetic release schedule for this fixture ends on its reference market date.
    ist = timezone(timedelta(hours=5, minutes=30))
    day = source_time(run["knowledge_cutoff"]).astimezone(ist).date()
    return datetime.combine(day, time.max, ist)


def availability_issue(row, cutoff):
    try:
        available = source_time(row["observed_at"])
        published = source_time(row.get("published_at", row["observed_at"]))
        if published > available or available > cutoff:
            return "outside_availability_window"
        if row["kind"] == "news" and cutoff - published > timedelta(days=30):
            return "outside_news_lookback"
    except (KeyError, TypeError, ValueError):
        return "invalid_source_time_or_fields"
    return None


def eligible_delta(row, snapshot, inactive, origin, cutoff):
    if row.get("fixture") is not (origin == "fixture"):
        return "different_data_origin"
    if row["id"] in inactive:
        return "previously_removed_or_superseded"
    issue = availability_issue(row, cutoff)
    if issue:
        return issue
    try:
        if row.get("supersedes") or row.get("version") in {"amended", "retracted"}:
            prior = snapshot.get(row.get("supersedes"))
            if not prior or row["kind"] not in {"filing", "cashflow"} or row["kind"] != prior["kind"]:
                return "unknown_revision_target"
            fields = ("metric", "currency", "unit", "basis", "period_end")
            if (row.get("period_type") == "instant") != (prior.get("period_type") == "instant"):
                return "incompatible_revision"
            if row.get("period_type") == "instant":
                if row.get("period_start") or prior.get("period_start"):
                    return "incompatible_revision"
            else:
                fields += ("period_start",)

            def identity(record):
                cik = record.get("cik")
                if not cik and origin == "live" and record.get("url") == filing_challenge.provider.SEC:
                    cik = filing_challenge.CIK
                return (record.get("symbol"), record.get("entity_id"), cik)

            if (row.get("version") not in {"amended", "retracted"} or
                any(not row.get(key) or row[key] != prior.get(key) for key in fields) or
                identity(row) != identity(prior) or
                source_time(row["observed_at"]) <= source_time(prior["observed_at"])):
                return "incompatible_revision"
    except (KeyError, TypeError, ValueError):
        return "invalid_source_time_or_fields"
    return None


def unique_observations(items):
    """A repeated HTML paragraph can have multiple locators for one passage ID."""
    unique = {}
    repeated_news = False
    for item in items:
        if item["id"] not in unique:
            unique[item["id"]] = item
            continue
        prior = unique[item["id"]]
        ignored = {"retrieved_at"}
        if item["kind"] == "news":
            ignored.add("locator")
            repeated_news = True
        if any(item.get(k) != prior.get(k) for k in (item.keys() | prior.keys()) - ignored):
            raise ValueError("Conflicting records for a single source identity")
    return list(unique.values()), repeated_news


def update_sentiment(items, origin, duplicates=()):
    """Rebuild the retained news corpus's derivative after a material change."""
    from sources.provider import _tone
    news = sorted((i for i in items if i["kind"] == "news" and i["id"] not in duplicates), key=lambda i: i["id"])
    retained = [i for i in items if i["kind"] != "sentiment"]
    # The fixture text is a frozen one-bulletin calculation. Without that bulletin it expires.
    if origin == "live" and news:
        retained.append(_tone(news))
    return retained


def recheck_bulletin(challenge, rows, snapshot, cutoff, symbol="INFY"):
    """A complete, newer extraction is required to replace a previously retained page."""
    from sources.provider import refresh_news_url
    refreshed = refresh_news_url(challenge["text"], symbol=symbol)
    if not refreshed:
        challenge["decision"] = "verification_unavailable"
        return [], set(), {}
    for row in refreshed:
        issue = filing_challenge.issuer_issue(row, symbol) or eligible_delta(row, snapshot, set(), "live", cutoff)
        if issue:
            challenge.update(decision=issue)
            return [], set(), {}
    oldest_new = min(source_time(row["observed_at"]) for row in refreshed)
    latest_old = max(source_time(row["observed_at"]) for row in rows)
    if oldest_new <= latest_old:
        return [], set(), {}
    if len(refreshed) == 1 and refreshed[0]["kind"] == "news_withdrawal":
        return refreshed, {row["id"] for row in rows}, {}
    if not all(row.get("eligible_passages_complete") for row in refreshed):
        challenge["decision"] = "incomplete_verification"
        return [], set(), {}
    current = {row["id"]: row for row in refreshed}
    obsolete = {row["id"] for row in rows} - current.keys()
    added = [row for row in refreshed if row["id"] not in snapshot]
    if added or obsolete:
        challenge["refreshed_document"] = {"url":challenge["text"],"source_sha256":refreshed[0]["source_sha256"],
                                           "observed_at":refreshed[0]["observed_at"]}
    return added, obsolete, current


def execute(workspace, run):
    from research.engine import analyze
    from research.forecast import CALCULATION_VERSION
    from sources.company_filings import COMPANIES
    from sources.provider import collect_detailed, verify_delta, verify_pdf_pages

    if not storage.save(run, "running", "ingestion"):
        return
    parent = storage.get(workspace, run["parent_id"]) if run["parent_id"] else None
    symbol = (parent or run).get("symbol", "INFY")
    run["symbol"] = symbol
    issuer_args = {"symbol": symbol} if symbol != "INFY" else {}
    challenge = run.get("challenge")
    scenario = None
    reuse = False
    if parent:
        items = list(parent["items"])
        run["origin_mode"] = parent.get("origin_mode", parent["mode"])
        run["knowledge_cutoff"] = parent["knowledge_cutoff"]
        run["scenario"] = parent.get("scenario")
        run["source_notices"] = list(parent.get("source_notices", []))
        inactive = set(parent.get("inactive_evidence_ids", []))
        retired_periods = {tuple(key) for key in parent.get("inactive_filing_periods", [])}
        prior_challenge = parent.get("challenge") or {}
        inactive.update(prior_challenge.get("superseded", []))
        if prior_challenge.get("decision") == "removed_from_comparison":
            inactive.add(prior_challenge["evidence_id"])
        if parent.get("delta_cutoff"):
            run["delta_cutoff"] = parent["delta_cutoff"]
        scenario = run["scenario"]
        kind, value = challenge["kind"], challenge["text"]
        prior_news_ids = {i["id"] for i in items if i["kind"] == "news"}
        if kind == "remove":
            retired_periods.update(key for i in items if i["id"] == value and (key := filing_challenge.period_key(i)))
            items = [i for i in items if i["id"] != value]
            inactive.add(value)
            challenge.update(decision="removed_from_comparison", evidence_id=value)
        elif kind == "hypothetical":
            run["scenario"] = scenario = value
            challenge["decision"] = "scenario_premise"
        else:
            match = next((i for i in items + run["source_notices"] if
                          (kind == "evidence" and value == i["text"]) or
                          (kind == "url" and value == i["url"]) or
                          (kind == "pdf" and challenge["sha256"] == i.get("document_sha256"))), None)
            challenge.update(decision="already_in_snapshot" if match else "unverified",
                             evidence_id=match["id"] if match else None)
            cutoff = comparison_clock(run)
            snapshot = {i["id"]: i for i in items}
            existing_news = [i for i in items if i["kind"] == "news" and i["url"] == value]
            delta = []
            current_passages = {}
            obsolete = set()
            original_accessions = set()
            document = filing_challenge.document_identity(value) if kind == "url" and run["origin_mode"] == "live" else None
            if document and document[0] != str(COMPANIES[symbol].get("cik") or "").lstrip("0"):
                challenge["decision"] = "different_issuer"
            elif document and symbol == "INFY":
                try:
                    delta, original_accessions = filing_challenge.read_filing(challenge, *document[1:])
                except (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError, HTTPException):
                    challenge["decision"] = "verification_unavailable"
            elif document:
                target = filing_challenge.registered_filing_url(symbol, document)
                if target:
                    recorded = next((i for i in items if i.get("url") == target), None)
                    if recorded:
                        challenge.update(decision="already_in_snapshot", evidence_id=recorded["id"])
                    try:
                        delta = verify_delta(kind, target, items, "live", **issuer_args)
                    except (OSError, ValueError, HTTPException, subprocess.SubprocessError):
                        challenge["decision"] = "verification_unavailable"
            elif kind == "url" and run["origin_mode"] == "live" and existing_news:
                delta, obsolete, current_passages = recheck_bulletin(challenge, existing_news, snapshot, cutoff, symbol)
            elif kind in {"url","evidence"} and (kind == "url" or not match):
                try:
                    delta = verify_delta(kind,value,items,run["origin_mode"], **issuer_args)
                except (OSError, ValueError, HTTPException, subprocess.SubprocessError):
                    challenge["decision"] = "verification_unavailable"
            if kind == "pdf" and not match:
                matched_pages = [p for p in challenge.get("passages", []) if p.get("visual_agreement") == "matched"]
                delta = verify_pdf_pages(matched_pages, items, run["origin_mode"], **issuer_args)
            scoped_delta = []
            for row in delta:
                issue = filing_challenge.issuer_issue(row, symbol)
                if issue:
                    challenge.setdefault("excluded", []).append({"id": row["id"], "reason": issue})
                else:
                    scoped_delta.append(row)
            delta = scoped_delta
            if run["origin_mode"] == "live":
                delta = filing_challenge.reconcile(challenge, delta, original_accessions, snapshot, retired_periods)
            reviewed = []
            notice_ids = {r["id"] for r in run["source_notices"]}
            for row in delta:
                if row["id"] in notice_ids:
                    challenge.update(decision="already_in_snapshot", evidence_id=row["id"])
                    continue
                reason = eligible_delta(row, snapshot, inactive, run["origin_mode"], cutoff)
                if not reason and not row.get("supersedes") and filing_challenge.period_key(row) in retired_periods:
                    reason = "previously_removed_or_superseded"
                if reason:
                    challenge.setdefault("excluded", []).append({"id":row["id"],"reason":reason})
                else:
                    reviewed.append(row)
            # Two competing revisions in one verification response cannot both
            # become the current version of the same filing observation.
            targets = {}
            for row in reviewed:
                if row.get("supersedes"):
                    targets.setdefault(row["supersedes"], set()).add(row["id"])
            conflicts = {target for target, ids in targets.items() if len(ids) > 1}
            if conflicts:
                challenge.setdefault("excluded", []).extend(
                    {"id": row["id"], "reason": "competing_filing_revisions"}
                    for row in reviewed if row.get("supersedes") in conflicts)
                reviewed = [row for row in reviewed if row.get("supersedes") not in conflicts]
                if not reviewed:
                    challenge["decision"] = "conflicting_evidence"
            if reviewed or obsolete:
                retired = {i["supersedes"] for i in reviewed if i.get("supersedes")} | obsolete
                inactive.update(retired)
                retired_periods.update(key for i in items if i["id"] in retired and (key := filing_challenge.period_key(i)))
                notices = [i for i in reviewed if i.get("version") == "retracted" or i["kind"] == "news_withdrawal"]
                run["source_notices"].extend(notices)
                items = [current_passages.get(i["id"], i) for i in items if i["id"] not in retired]
                items.extend(i for i in reviewed if i not in notices)
                change_time = [i["observed_at"] for i in reviewed]
                if challenge.get("refreshed_document"):
                    change_time.append(challenge["refreshed_document"]["observed_at"])
                newest = max(change_time, key=source_time)
                run["delta_cutoff"] = max((run.get("delta_cutoff", newest), newest), key=source_time)
                decision = "corroborated"
                if notices:
                    decision = "publisher_withdrawal" if any(i["kind"] == "news_withdrawal" for i in notices) else "issuer_retraction"
                challenge.update(decision=decision,
                                 evidence_ids=[i["id"] for i in reviewed], superseded=sorted(retired),
                                 delta_timing="after_baseline" if source_time(newest)>source_time(run["knowledge_cutoff"])
                                 else "available_by_baseline")
            reuse = not reviewed and not obsolete
        run["inactive_evidence_ids"] = sorted(inactive)
        run["inactive_filing_periods"] = sorted(retired_periods)

    else:
        items, run["source_issues"] = collect_detailed(run["mode"], **issuer_args)
        run["origin_mode"] = run["mode"]
        run["knowledge_cutoff"] = max((i["observed_at"] for i in items), default=None) if run["mode"] == "fixture" else storage.now()
        if run["mode"] == "live":
            cutoff = source_time(run["knowledge_cutoff"])
            retained = []
            for row in items:
                issue = filing_challenge.issuer_issue(row, symbol) or availability_issue(row, cutoff)
                if issue or row.get("fixture") is not False:
                    run["source_issues"].append(f"Excluded {row['id']}: {issue or 'different_data_origin'}")
                else:
                    retained.append(row)
            if any(row["kind"] == "news" and row not in retained for row in items):
                retained = update_sentiment(retained,"live")
            items = retained
    items, repeated_news = unique_observations(items)
    duplicates = duplicate_bulletins(items, parent or {})
    news_changed = parent and {i["id"] for i in items if i["kind"] == "news"} != prior_news_ids
    if news_changed or ((duplicates or repeated_news) and not parent):
        items = update_sentiment(items, run["origin_mode"], duplicates)
    if challenge and challenge.get("decision") == "corroborated" and challenge.get("evidence_ids") and not challenge.get("superseded"):
        if all(item_id in duplicates for item_id in challenge["evidence_ids"]):
            challenge["decision"] = "duplicate_bulletin"
    run["duplicate_news"] = duplicates
    effective_items = [i for i in items if i["id"] not in duplicates]
    previous_versions = None
    if parent:
        previous_versions = parent.get("method_versions") or method_versions(parent["result"])
        old_material = parent.get("material_input_fingerprint")
        if old_material and material_fingerprint(effective_items, run["origin_mode"], scenario, previous_versions, symbol) == old_material:
            reuse = True
    run["items"] = items
    run["snapshot_hash"] = fingerprint(items)
    if not storage.save(run, "running", "snapshot_frozen", {"items": len(items), "hash": run["snapshot_hash"]}):
        return
    mode = "hypothetical" if scenario else run["origin_mode"]
    if reuse:
        run["result"] = parent["result"].copy()
    else:
        if run["origin_mode"] == "live":
            issuer_args["as_of"] = run["knowledge_cutoff"]
        run["result"] = analyze(effective_items, mode, scenario, **issuer_args)
    run["method_versions"] = previous_versions if reuse else method_versions(run["result"], CALCULATION_VERSION)
    run["material_input_fingerprint"] = material_fingerprint(effective_items, run["origin_mode"], scenario, run["method_versions"], symbol)
    if parent:
        run["method_changes"] = {} if reuse else {
            field: {"before": previous_versions.get(field), "after": value}
            for field, value in run["method_versions"].items() if previous_versions.get(field) != value
        }
        run["reused_decision"] = reuse
        run["baseline_revision_id"] = parent["result"].get("forecast", {}).get("revision_id")
        run["forecast_context"] = {"branch": run["mode"], "performance_eligible": False,
                                   "reused_baseline_revision": reuse}
        storage.scope_branch_forecast(run)
        run["changes"] = {} if reuse else {k: {"before": parent["result"].get(k), "after": run["result"].get(k)}
                          for k in ("claims", "judge", "filing_outlook", "forecast", "risk") if parent["result"].get(k) != run["result"].get(k)}
    if storage.save(run, "running", "analysis_validated"):
        finish_validated(run)


def finish_validated(run):
    if run["mode"] == "fixture":
        from .paper import demo
        demo(run)
    result_status = run["result"].get("status", "degraded")
    status = "succeeded" if result_status in {"ok","succeeded","complete","completed","fixture"} else "degraded"
    storage.save(run, status, "finished", {"result_status":result_status})
