"""Corroborate a submitted Infosys filing link using bounded, server-chosen SEC sources."""
from datetime import date, datetime
from decimal import Decimal
from http.client import HTTPException
import hashlib
import json
import re
from urllib.parse import urlsplit

from sources import provider

CIK = "1067491"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK0001067491.json"
DOCUMENT = re.compile(r"/Archives/edgar/data/1067491/(\d{18})/([A-Za-z0-9_.-]{1,150})")



def link_identity(url):
    parts = urlsplit(url)
    path = DOCUMENT.fullmatch(parts.path)
    if (parts.scheme != "https" or parts.netloc != "www.sec.gov" or
            parts.query or parts.fragment or not path):
        return None
    number, filename = path.groups()
    return f"{number[:10]}-{number[10:12]}-{number[12:]}", filename


def period_key(row):
    """Group a filing fact across the two reviewed distributions and older snapshots."""
    if row.get("kind") not in {"filing", "cashflow"} or row.get("fixture") is not False:
        return None
    cik = row.get("cik")
    if str(cik) != CIK and not (cik is None and row.get("url") == provider.SEC):
        return None
    fields = ("metric", "currency", "unit", "basis", "period_end")
    if not all(row.get(key) for key in fields):
        return None
    start = row.get("period_start")
    if not start and row.get("period_type") != "instant":
        return None
    return tuple(row[key] for key in fields) + (start or "instant",)


def read_filing(challenge, accession, filename):
    """Return confirmed observations and the original annual filing accessions eligible for amendment."""
    index_name = accession + "-index.htm"
    if accession == provider.ANNUAL_ACCESSION and filename in (index_name, provider.ANNUAL_REPORT.rsplit("/", 1)[1]):
        rows = provider._archived_filings()
        try:
            rows.extend(provider._archived_financials())
        except (OSError, ValueError, KeyError, TypeError, ArithmeticError, HTTPException):
            challenge["coverage_gap"] = "Additional income, cash flow and balance-sheet records unavailable."
        return rows, set()

    raw_metadata = provider._read(SUBMISSIONS)
    metadata = json.loads(raw_metadata)
    if str(metadata["cik"]).lstrip("0") != CIK:
        raise provider.SourceUnavailable("Unexpected submissions issuer")
    recent = metadata["filings"]["recent"]
    accessions = recent["accessionNumber"]
    if accessions.count(accession) != 1:
        return [], set()
    index = accessions.index(accession)
    form, report_end, filed, primary, accepted = (
        recent[field][index] for field in ("form", "reportDate", "filingDate", "primaryDocument", "acceptanceDateTime"))
    if form not in {"20-F", "20-F/A"} or filename not in (primary, index_name):
        return [], set()
    publication = datetime.fromisoformat(accepted)
    if (publication.utcoffset() is None or date.fromisoformat(report_end) > date.fromisoformat(filed)
            or not re.fullmatch(r"[A-Za-z0-9_-]+\.html?", primary, re.I)):
        raise provider.SourceUnavailable("Invalid annual report metadata")

    raw_facts = provider._read(provider.SEC)
    facts = json.loads(raw_facts)
    if (str(facts["cik"]).lstrip("0"), facts["taxonomy"], facts["tag"]) != (CIK, "ifrs-full", provider.REVENUE_TAG):
        raise provider.SourceUnavailable("Unexpected SEC entity or concept")
    candidates = []
    for ordinal, fact in enumerate(facts["units"]["USD"]):
        if (fact.get("accn"), fact.get("end"), fact.get("filed"), fact.get("form")) != (accession, report_end, filed, form):
            continue
        if not fact.get("start") or not 360 <= (date.fromisoformat(report_end) - date.fromisoformat(fact["start"])).days <= 371:
            continue
        amount = Decimal(str(fact["val"]))
        if not amount.is_finite() or amount <= 0:
            raise provider.SourceUnavailable("Invalid annual revenue")
        candidates.append((ordinal, fact))
    if len(candidates) != 1:
        return [], set()
    ordinal, fact = candidates[0]
    excerpt = json.dumps(fact, sort_keys=True, separators=(",", ":"))
    # Retain the same observation identity as normal SEC ingestion.
    record = dict(id="sec-" + provider.digest(excerpt), kind="filing", fixture=False, shareable_with_model=True,
                  metric="revenue", currency="USD", unit="USD", basis="consolidated", cik=CIK,
                  accession=accession, form=form, period_start=fact["start"], period_end=report_end, value=str(fact["val"]),
                  title=f"Infosys · Form {form} annual revenue",
                  text=f"Infosys reported consolidated IFRS revenue of USD {fact['val']} for {fact['start']} to {report_end}.",
                  url=f"https://www.sec.gov/Archives/edgar/data/{CIK}/{accession.replace('-', '')}/{primary}",
                  locator=f"Form {form} · IFRS {provider.REVENUE_TAG} · USD · {report_end}",
                  observed_at=accepted, timestamp_basis="EDGAR acceptance time", retrieved_at=provider.stamp(provider.now()),
                  source_excerpt=excerpt, source_sha256=hashlib.sha256(raw_facts).hexdigest(),
                  distribution_url=provider.SEC, distribution_locator=f"/units/USD/{ordinal}",
                  metadata_url=SUBMISSIONS, metadata_locator=f"/filings/recent/acceptanceDateTime/{index}",
                  metadata_sha256=hashlib.sha256(raw_metadata).hexdigest())
    originals = {number for i, number in enumerate(accessions) if recent["form"][i] == "20-F"
                 and recent["reportDate"][i] == report_end and recent["filingDate"][i] <= filed}
    return [record], originals


def reconcile(challenge, rows, originals, snapshot, retired_periods):
    verified = []
    for row in rows:
        key = period_key(row)
        if key is None or row.get("supersedes"):
            verified.append(row)
            continue
        matching = [item for item in snapshot.values() if period_key(item) == key]
        if row["id"] in snapshot:
            challenge.update(decision="already_in_snapshot", evidence_id=row["id"])
            continue
        if len(matching) == 1:
            old = matching[0]
            if old.get("accession") == row["accession"] and Decimal(str(old["value"])) == Decimal(row["value"]):
                challenge.update(decision="already_in_snapshot", evidence_id=old["id"])
                continue
            if (row.get("form") == "20-F/A" and originals == {old.get("accession")}
                    and Decimal(str(old["value"])) != Decimal(row["value"])):
                verified.append(dict(row, version="amended", supersedes=old["id"]))
                continue
        if matching or key in retired_periods:
            challenge.setdefault("excluded", []).append({"id": row["id"], "reason": "unresolved_filing_lineage"})
            continue
        verified.append(row)
    return verified
