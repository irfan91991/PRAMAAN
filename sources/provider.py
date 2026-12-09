"""Read-only, bounded source ingestion for Infosys. No ledger or model authority."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
from http.client import HTTPException, HTTPSConnection
import ipaddress
import json
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
import time
from urllib.parse import urlencode, urlsplit
from .market import collect_reference, MarketUnavailable

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
REVENUE_TAG = "RevenueFromContractsWithCustomers"
SEC = f"https://data.sec.gov/api/xbrl/companyconcept/CIK0001067491/ifrs-full/{REVENUE_TAG}.json"
ARCHIVE_DATASET = "CyberMax-tools/figurewell-sec-xbrl-financials"
ARCHIVE_REVISION = "63433fec044d25fa9e96654882441ed647f36177"
ARCHIVE_OFFSET = 2093071
ARCHIVE_URL = "https://datasets-server.huggingface.co/rows?" + urlencode({
    "dataset": ARCHIVE_DATASET, "config": "facts", "split": "train", "offset": ARCHIVE_OFFSET, "length": 2})
ANNUAL_REPORT = "https://www.sec.gov/Archives/edgar/data/1067491/000119312526270520/infy-20260331.htm"
GOV = "https://www.gov.uk"
LICENSE = "Contains public sector information licensed under the Open Government Licence v3.0."
NEWS_PATH = re.compile(r"/government/news/[a-z0-9][a-z0-9-]{0,240}")
LIMIT = 1024 * 1024


class SourceUnavailable(ValueError):
    pass


def now():
    return datetime.now(timezone.utc)


def stamp(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def _read(url):
    """Internal GET only. Connect to the vetted address with original hostname for TLS."""
    parsed = urlsplit(url)
    if parsed.scheme != "https" or (parsed.netloc not in {"www.gov.uk", "data.sec.gov"} and url != ARCHIVE_URL):
        raise SourceUnavailable("Unapproved provider endpoint")
    deadline = time.monotonic() + 7
    results = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    if not results or any(not ipaddress.ip_address(info[4][0]).is_global for info in results):
        raise SourceUnavailable("Provider did not resolve to public addresses")
    host = parsed.hostname
    connection = HTTPSConnection(host, timeout=5)
    try:
        ip = results[0][4][0]
        with socket.create_connection((ip, 443), timeout=4) as tcp:
            connection.sock = ssl.create_default_context().wrap_socket(tcp, server_hostname=host)
            connection.request("GET", parsed.path + ("?" + parsed.query if parsed.query else ""),
                headers={"User-Agent": "PRAMAAN/0.1 (https://github.com/kayden-vs/PRAMAAN)",
                         "Accept": "application/json", "Accept-Encoding": "identity"})
            response = connection.getresponse()
            if response.status != 200:
                raise SourceUnavailable(f"{host} HTTP {response.status}")
            if url == ARCHIVE_URL and response.headers.get("x-revision") != ARCHIVE_REVISION:
                raise SourceUnavailable("Annual filing archive revision changed; review the source locator")
            if response.headers.get_content_type() != "application/json" or response.headers.get("Content-Encoding", "identity") != "identity":
                raise SourceUnavailable(f"{host} unsupported response format")
            chunks = bytearray()
            while len(chunks) <= LIMIT:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise SourceUnavailable("Provider response timed out")
                # HTTP/1.1 close may detach the socket after getresponse().
                if connection.sock:
                    connection.sock.settimeout(remaining)
                part = response.read1(min(65536, LIMIT + 1 - len(chunks)))
                if not part:
                    return bytes(chunks)
                chunks.extend(part)
            raise SourceUnavailable("Provider response exceeds 1 MiB")
    finally:
        connection.close()


def _fixtures(name):
    return json.loads((FIXTURES / name).read_text())


def _filings():
    raw = _read(SEC)
    obj = json.loads(raw)
    if (str(obj["cik"]).lstrip("0"), obj["taxonomy"], obj["tag"]) != ("1067491", "ifrs-full", REVENUE_TAG):
        raise SourceUnavailable("Unexpected SEC entity or concept")
    candidates = []
    for i, row in enumerate(obj["units"].get("USD", [])):
        if row.get("form") not in {"20-F", "20-F/A"} or not row.get("start"):
            continue
        start, end, filed = (date.fromisoformat(row[k]) for k in ("start", "end", "filed"))
        value = Decimal(str(row["val"]))
        if not 360 <= (end-start).days <= 371 or not value.is_finite() or value <= 0:
            continue
        if end > filed or filed >= now().date() or not re.fullmatch(r"\d{10}-\d{2}-\d{6}", row["accn"]):
            continue
        candidates.append((end, filed, i, row))
    output = []
    seen = set()
    for end, filed, i, row in sorted(candidates, reverse=True):
        if end in seen:
            continue
        seen.add(end)
        excerpt = json.dumps(row, sort_keys=True, separators=(",", ":"))
        output.append(dict(id="sec-"+digest(excerpt), title="Infosys · annual IFRS revenue",
            text=f"Infosys reported consolidated IFRS revenue of USD {row['val']} for {row['start']} to {end}.",
            url=SEC, locator=f"/units/USD/{i}", kind="filing", fixture=False, shareable_with_model=True,
            value=str(row["val"]), unit="USD", currency="USD", period_end=str(end), period_start=row["start"],
            basis="consolidated", metric="revenue", accession=row["accn"], source_excerpt=excerpt,
            observed_at=stamp(datetime.combine(filed + timedelta(days=1), datetime.min.time(),timezone.utc) + timedelta(hours=5)),
            timestamp_basis="Conservative availability after the SEC filing date (US Eastern).",
            retrieved_at=stamp(now()), source_sha256=hashlib.sha256(raw).hexdigest()))
        if len(output) == 2:
            break
    if not output:
        raise SourceUnavailable("No matching SEC annual currency and period")
    return output


def _archived_filings():
    """Retrieve two primary-checked annual observations from the reviewed CC0 release."""
    raw = _read(ARCHIVE_URL)
    rows = json.loads(raw)["rows"]
    if len(rows) != 2:
        raise SourceUnavailable("Incomplete annual filing archive response")
    retrieved = stamp(now())
    response_hash = hashlib.sha256(raw).hexdigest()
    items = []
    for year, entry in zip((2025, 2026), rows):
        row = entry["row"]
        period_end = f"{year}-03-31"
        identity = (row["adsh"], row["cik"], row["ticker"], row["form"], row["taxonomy"], row["tag"],
                    row["fiscal_year"], row["fiscal_period"], row["duration_quarters"], row["period_end"], row["uom"])
        if (identity != ("0001193125-26-270520", "1067491", "INFY", "20-F", "ifrs", REVENUE_TAG,
                         "2026", "FY", 4, period_end, "USD") or entry["row_idx"] != ARCHIVE_OFFSET + len(items)
                or entry["truncated_cells"]):
            raise SourceUnavailable("Unexpected annual filing archive row")
        value = Decimal(str(row["value"]))
        if not value.is_finite() or value <= 0 or value != value.to_integral_value():
            raise SourceUnavailable("Invalid annual revenue in the filing archive")
        value = str(int(value))
        excerpt = json.dumps(row, sort_keys=True, separators=(",", ":"))
        items.append(dict(id="figurewell-" + digest(excerpt), kind="filing", fixture=False,
            title="Infosys · FY2026 Form 20-F comparative annual revenue",
            text=f"Infosys reported consolidated revenue of USD {value} for the fiscal year ended {period_end}.",
            url=ANNUAL_REPORT, locator=f"Consolidated Statements of Comprehensive Income · Revenues · {year}",
            cik="1067491", accession=row["adsh"], form="20-F", unit="USD", currency="USD", metric="revenue",
            basis="consolidated", period_start=f"{year-1}-04-01", period_end=period_end, value=value,
            observed_at="2026-06-15T15:03:56Z", timestamp_basis="Original EDGAR accession acceptance time.",
            retrieved_at=retrieved, source_sha256=response_hash, source_excerpt=excerpt, shareable_with_model=True,
            distribution_url=ARCHIVE_URL, distribution_locator=f"facts/train row {entry['row_idx']}, value (USD)",
            distribution_revision=ARCHIVE_REVISION, licence_url="https://creativecommons.org/publicdomain/zero/1.0/",
            attribution="SEC Financial Statement Data Sets, distributed by Figurewell under CC0.",
            coverage="Reviewed FY2026 annual filing. Subsequent quarterly reports and amendments are outside this archive selection."))
    return items


def _news_page(path):
    if not NEWS_PATH.fullmatch(path):
        return []
    raw = _read(GOV + "/api/content" + path)
    proc = subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("_extract.py"))],
        input=raw, capture_output=True, env={}, timeout=4, cwd="/")
    if proc.returncode:
        raise SourceUnavailable("Incomplete GOV.UK body extraction")
    page = json.loads(proc.stdout)
    if page["path"] != path or page["type"] not in {"news_story","press_release"}:
        return []
    published, updated = (datetime.fromisoformat(page[k]) for k in ("published","updated"))
    if not now()-timedelta(days=30) <= published <= updated <= now():
        return []
    rows = []
    for ordinal, passage in page["passages"]:
        rows.append(dict(id="govuk-"+digest(path+"|"+passage), kind="news", url=GOV+path,
            title=page["title"], text=passage, locator=f"details.body · visible paragraph/list item {ordinal}",
            observed_at=stamp(updated), published_at=stamp(published), retrieved_at=stamp(now()),
            fixture=False, shareable_with_model=True, source_sha256=hashlib.sha256(raw).hexdigest(),
            publisher="GOV.UK", attribution=LICENSE, licence_url="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
            eligible_passages_complete=page["eligible_passage_count"] == len(page["passages"]),
            support="Attributed government bulletin", extraction="Selected issuer-mention paragraph. Surrounding coverage is partial."))
    return rows


def _news():
    query = urlencode([("q","Infosys"),("count","6"),("filter_format","press_release"),("filter_format","news_story"),
        ("order","-public_timestamp"),("fields","link,public_timestamp")])
    results = json.loads(_read(GOV + "/api/search.json?" + query))["results"]
    rows = []
    seen = set()
    for item in results[:3]:
        path = item["link"]
        if path not in seen and datetime.fromisoformat(item["public_timestamp"]) >= now()-timedelta(days=30):
            seen.add(path)
            rows.extend(_news_page(path))
    if not rows:
        raise SourceUnavailable("No qualifying GOV.UK Infosys coverage in 30 days")
    return rows + [_tone(rows)]


def refresh_news_url(url):
    """Independently re-read the approved page. Absence or outage cannot establish withdrawal."""
    try:
        link = urlsplit(url)
        if link.scheme != "https" or link.netloc != "www.gov.uk" or link.query or link.fragment or not NEWS_PATH.fullmatch(link.path):
            return None
        return _news_page(link.path) or None
    except (OSError, ValueError, KeyError, TypeError, HTTPException, subprocess.SubprocessError):
        return None


def _tone(rows):
    positives = {"improved","growth","gains","recovery","optimistic"}
    negatives = {"delays","decline","loss","losses","slowdown","pessimistic"}
    tokens = re.findall(r"[a-z]+", " ".join(row["text"] for row in rows).lower())
    pos = sum(word in positives for word in tokens)
    neg = sum(word in negatives for word in tokens)
    status = "No directional words detected" if pos == neg == 0 else ("Balanced" if pos == neg else ("Positive" if pos > neg else "Negative"))
    ids = ",".join(sorted(row["id"] for row in rows))
    articles = len({row["url"] for row in rows})
    return dict(id="tone-"+digest("lexicon-v1|"+ids), title="GOV.UK bulletin vocabulary", kind="sentiment",
        text=f"{status}. {pos} positive and {neg} negative words across {articles} unique GOV.UK bulletin(s) mentioning Infosys in the last 30 days.",
        fixture=False, shareable_with_model=True, url=rows[0]["url"], locator="Derived from retained article passages.",
        observed_at=max(row["observed_at"] for row in rows), source_ids=ids, retrieved_at=stamp(now()),
        positive_words=",".join(sorted(positives)), negative_words=",".join(sorted(negatives)), method="lexicon-v1",
        window_days="30", attribution=LICENSE)


def collect_detailed(mode):
    if mode == "fixture":
        return _fixtures("infosys.json"), []
    if mode != "live":
        raise ValueError("Expected live or fixture mode")
    items, errors = [], []
    with ThreadPoolExecutor(max_workers=2) as pool:
        requests = {name: pool.submit(call) for name, call in [("SEC filings", _filings), ("GOV.UK news", _news)]}
        for name, job in requests.items():
            try:
                items.extend(job.result())
            except (OSError, ValueError, TypeError, KeyError, ArithmeticError, HTTPException, subprocess.SubprocessError) as exc:
                errors.append(f"{name}: {str(exc)[:180]}")
                if name == "SEC filings":
                    try:
                        items.extend(_archived_filings())
                    except (OSError, ValueError, TypeError, KeyError, ArithmeticError, HTTPException) as archive_error:
                        errors[-1] += f"; annual filing archive unavailable: {str(archive_error)[:150]}"
                    else:
                        errors[-1] += "; using a separately retrieved FY2026 Form 20-F from the Figurewell archive."
    try:
        items.extend(collect_reference())
    except MarketUnavailable as exc:
        errors.append(str(exc))
    return items, errors


def collect(mode):
    items, errors = collect_detailed(mode)
    if not items:
        raise SourceUnavailable(" | ".join(errors))
    return items


def verify_delta(kind, text, base_items, origin_mode):
    if kind not in {"evidence","url"} or not isinstance(text,str) or not 1 <= len(text) <= 16000:
        return []
    submitted = " ".join(text.split())
    if origin_mode == "fixture":
        candidates = _fixtures("infosys-amendments.json") + _fixtures("infosys-retractions.json")
    elif origin_mode == "live":
        if kind == "url":
            if submitted == ANNUAL_REPORT:
                candidates = _archived_filings()
            else:
                candidates = refresh_news_url(submitted) or []
        else:
            candidates, _ = collect_detailed("live")
    else:
        return []
    existing = {r["id"] for r in base_items}
    return [r for r in candidates if r["id"] not in existing and
        ((kind == "url" and submitted == r["url"]) or (kind == "evidence" and submitted == " ".join(r["text"].split())))]


def verify_pdf_pages(pages, base_items, origin_mode):
    # Only the independently retrieved record enters research. Page text is a search hint.
    texts = set()
    for page in pages[:3]:
        if page.get("truncated") is not False or page.get("visual_agreement") != "matched":
            continue
        excerpt = page["excerpt"]
        texts.add(" ".join(excerpt.split()))
        texts.update(" ".join(line.split()) for line in excerpt.splitlines() if line.strip())
    if not texts:
        return []
    if origin_mode == "fixture":
        candidates = _fixtures("infosys-amendments.json") + _fixtures("infosys-retractions.json")
    elif origin_mode == "live":
        candidates, _ = collect_detailed("live")
    else:
        return []
    existing = {row["id"] for row in base_items}
    return [row for row in candidates if row["id"] not in existing and " ".join(row["text"].split()) in texts]
