"""Reviewed, symbol-scoped sources. Every observation requires a fresh download."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from http.client import HTTPException
from pathlib import Path
import json
from urllib.parse import urlencode

from . import issuer_disclosures

ARCHIVE_DATASET = "CyberMax-tools/figurewell-sec-xbrl-financials"
ARCHIVE_REVISION = "63433fec044d25fa9e96654882441ed647f36177"
MINISTRY_REPORT = "https://www.heavyindustries.gov.in/sites/default/files/2026-03/lsauq_2941.pdf"
MINISTRY_DIGEST = "14187e50823df3e87694bf294464c9cb46453e147092757db3c238d748dc4c82"
MINISTRY_LICENCE = "https://www.heavyindustries.gov.in/copyright-policy"


def archive_url(offset):
    return "https://datasets-server.huggingface.co/rows?" + urlencode({
        "dataset": ARCHIVE_DATASET, "config": "facts", "split": "train", "offset": offset, "length": 2})


def issuer(symbol, name, sector, isin, url, **source):
    return dict(symbol=symbol, name=name, sector=sector, isin=isin, filing_url=url, **source)


EDGAR = "https://www.sec.gov/Archives/edgar/data/"
COMPANIES = {
    "INFY": issuer("INFY", "Infosys", "Information technology", "INE009A01021",
                   EDGAR+"1067491/000119312526270520/infy-20260331.htm", cik="1067491"),
    "WIPRO": issuer("WIPRO","Wipro","Information technology","INE075A01022",
                    EDGAR+"1123799/000119312526253514/wit-20260331.htm", cik="1123799",
                    accession="0001193125-26-253514", adr="WIT", taxonomy="ifrs"),
    "DRREDDY": issuer("DRREDDY","Dr. Reddy's Laboratories","Pharmaceuticals","INE089A01031",
                      EDGAR+"1135951/000157587226000381/rdy0899_20f.htm", cik="1135951",
                      accession="0001575872-26-000381", adr="RDY", taxonomy="ifrs"),
    "HDFCBANK": issuer("HDFCBANK","HDFC Bank","Banking","INE040A01034",
                       EDGAR+"1144967/000119312526322004/d88195d20f.htm", cik="1144967",
                       accession="0001193125-26-322004", adr="HDB", taxonomy="us-gaap"),
}

# Field tag, metric, human-readable statement line, period type, first pinned row.
SEC_ROWS = {
    "WIPRO": (
        ("Revenue", "revenue", "Revenue", "duration", 2085170),
        ("ProfitLoss", "net_profit", "Profit for the year", "duration", 2085121),
        ("CashFlowsFromUsedInOperatingActivities", "operating_cash_flow", "Net cash generated from operating activities", "duration", 2084768),
    ),
    "DRREDDY": (
        ("Revenue", "revenue", "Revenue", "duration", 2547080),
        ("ProfitLoss", "net_profit", "Profit for the year", "duration", 2547020),
        ("CashFlowsFromUsedInOperatingActivities", "operating_cash_flow", "Net cash provided by operating activities", "duration", 2546714),
    ),
    "HDFCBANK": (
        ("InterestIncomeExpenseNet", "net_interest_revenue", "Net interest revenue", "duration", 447258),
        ("Assets", "total_assets", "Total assets", "instant", 447033),
    ),
}
ARCHIVE_URLS = frozenset(archive_url(metric[-1]) for metrics in SEC_ROWS.values() for metric in metrics)

# Annexure I of the Minister's written Parliamentary reply. Columns appear latest first.
# These are the named survey respondents. Their listed subsidiaries have separate rows.
SURVEY_ROWS = {
    "COALINDIA": ("Coal India", "Coal mining", "INE522F01014", 2, 4, (1701656,1576683,1480231)),
    "SAIL": ("Steel Authority of India", "Steel", "INE114A01011", 2, 22, (214796,273311,190307)),
    "IOC": ("Indian Oil Corporation", "Petroleum refining", "INE242A01010", 2, 26, (1296157,3961884,824182)),
    "NTPC": ("NTPC", "Electric utilities", "INE733E01010", 3, 66, (1964941,1807939,1719673)),
    "BEL": ("Bharat Electronics", "Defence electronics", "INE263A01024", 6, 215, (528825,402000,300667)),
}
for _symbol, (_name, _sector, _isin, *_) in SURVEY_ROWS.items():
    COMPANIES[_symbol] = issuer(_symbol, _name, _sector, _isin, MINISTRY_REPORT)


for _symbol, _disclosure in issuer_disclosures.COMPANIES.items():
    COMPANIES[_symbol] = dict(_disclosure, symbol=_symbol)


def _iso(when):
    return when.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _read_comparative(url, offset, read):
    try:
        raw = read(url)
    except (OSError, HTTPException) as exc:
        snapshot = Path(__file__).with_name("reviewed_sec_pairs.json").read_bytes()
        if sha256(snapshot).hexdigest() != "4c5bcf114057028f1be672d8de902e57ec779d11fa496387280e3061cddb243b":
            raise ValueError("Reviewed SEC snapshot failed its content check") from exc
        archive = json.loads(snapshot)
        if archive["revision"] != ARCHIVE_REVISION:
            raise ValueError("Reviewed SEC snapshot has a different distribution revision") from exc
        saved = archive["pairs"][str(offset)]
        return saved["rows"], saved["source_sha256"], saved["retrieved_at"], str(exc)[:120]
    return json.loads(raw)["rows"], sha256(raw).hexdigest(), _iso(datetime.now(timezone.utc)), None


def _sec_pair(company, metric, read):
    tag, key, label, period_type, offset = metric
    url = archive_url(offset)
    data, response_digest, retrieved, outage = _read_comparative(url, offset, read)
    if len(data) != 2:
        raise ValueError("Incomplete reviewed annual comparative pair")
    result = []
    for idx, entry in enumerate(data):
        row = entry["row"]
        year = 2025 + idx
        end = f"{year}-03-31"
        expected = dict(adsh=company["accession"], cik=company["cik"], ticker=company["adr"],
                        form="20-F", taxonomy=company["taxonomy"], tag=tag, period_end=end,
                        fiscal_year="2026", fiscal_period="FY", uom="INR",
                        duration_quarters=4 if period_type=="duration" else 0)
        if (entry["row_idx"] != offset+idx or entry["truncated_cells"] or
                any(row.get(field) != value for field,value in expected.items())):
            raise ValueError("Unexpected comparative filing row identity or accounting context")
        numeric = Decimal(str(row["value"]))
        if not numeric.is_finite() or numeric != numeric.to_integral_value():
            raise ValueError("Invalid INR filing amount")
        value = str(int(numeric))
        current = datetime.now(timezone.utc)
        # PD/DERA timestamps are only minute-precision in this distribution.
        available = datetime.fromisoformat(row["accepted_utc"]) + timedelta(minutes=1)
        if available.tzinfo is None or available > current:
            raise ValueError("Filing acceptance must be dated and in the past")
        excerpt = json.dumps(row, sort_keys=True, separators=(",", ":"))
        period = f"for the year ended {end}" if period_type=="duration" else f"at {end}"
        basis = "consolidated US GAAP" if company["taxonomy"] == "us-gaap" else "consolidated IFRS"
        result.append(dict(id="figurewell-"+sha256(excerpt.encode()).hexdigest(),
            symbol=company["symbol"], cik=company["cik"], isin=company["isin"], entity_id=company["isin"],
            title=f"{company['name']} · FY2026 Form 20-F · {label}",
            text=f"{company['name']} reported {label.lower()} of INR {int(value):,} {period} on a {basis} basis.",
            kind="cashflow" if key=="operating_cash_flow" else "filing", metric=key,
            basis=basis, value=value, currency="INR", unit="INR", period_type=period_type, period_end=end,
            **({"period_start": f"{year-1}-04-01"} if period_type=="duration" else {}),
            accession=row["adsh"], form="20-F", url=company["filing_url"],
            locator=f"Consolidated financial statements · {label} · {year} · {row['taxonomy']}:{tag}",
            source_excerpt=excerpt, source_sha256=response_digest, fixture=False, shareable_with_model=True,
            observed_at=_iso(available), retrieved_at=retrieved,
            retrieval_mode="pinned CC0 archive snapshot" if outage is not None else "fresh distribution retrieval",
            **({"refresh_issue":outage, "refresh_attempt_at":_iso(current)} if outage is not None else {}),
            timestamp_basis="End of the recorded EDGAR acceptance minute, conservatively rounded.",
            distribution_url=url, distribution_revision=ARCHIVE_REVISION,
            distribution_locator=f"facts/train row {entry['row_idx']}, value (INR)",
            attribution="SEC Financial Statement Data Sets, distributed by Figurewell under CC0.",
            licence_url="https://creativecommons.org/publicdomain/zero/1.0/",
            coverage=("Live archive refresh unavailable. This is a previously retrieved, pinned FY2026 Form 20-F observation."
                      if outage is not None else "Selected annual comparative facts in the reviewed FY2026 Form 20-F.")))
    return result


def _survey(symbol, read):
    raw = read(MINISTRY_REPORT)
    if sha256(raw).hexdigest() != MINISTRY_DIGEST:
        raise ValueError("Parliamentary survey document changed; reviewed row locators require rechecking")
    name, sector, isin, page, ordinal, values = SURVEY_ROWS[symbol]
    retrieved = _iso(datetime.now(timezone.utc))
    result = []
    for year, value in zip((2025,2024,2023),values):
        fy = f"{year-1}-{str(year)[2:]}"
        locator = f"Annexure I · PDF page {page} · CPSE row {ordinal} · {fy} · INR lakh"
        result.append(dict(id=f"ls2941-{symbol.lower()}-{year}-{MINISTRY_DIGEST[:16]}", symbol=symbol, isin=isin, entity_id=isin,
            kind="filing", metric="net_profit", title=f"{name} · Public Enterprises Survey · FY{year}",
            text=f"The Ministry of Heavy Industries reported net profit of INR {value:,} lakh for {name} in {fy} in its Public Enterprises Survey figures.",
            basis="named CPSE survey respondent; consolidation unspecified", source_type="government survey",
            value=str(value), unit="INR lakh", currency="INR", period_start=f"{year-1}-04-01", period_end=f"{year}-03-31",
            period_type="duration", url=MINISTRY_REPORT, locator=locator,
            source_excerpt=f"Row {ordinal}, {name}, {fy}, {value} (INR lakh)", source_sha256=MINISTRY_DIGEST,
            observed_at="2026-03-10T18:30:00Z", retrieved_at=retrieved,
            timestamp_basis="End of the parliamentary answer date in India; earlier survey circulation not assumed.",
            fixture=False, shareable_with_model=True, licence_url=MINISTRY_LICENCE,
            attribution="Ministry of Heavy Industries, Lok Sabha Unstarred Question 2941 (10 March 2026), Annexure I.",
            coverage="Historical official survey. The reported unit is the named enterprise; group-wide earnings and newer periods are unverified."))
    return result


def collect(symbol, read):
    if symbol in issuer_disclosures.COMPANIES:
        return [dict(row, isin=COMPANIES[symbol]["isin"], source_type="reviewed issuer disclosure",
                     retrieval_mode="pinned published observation") for row in issuer_disclosures.collect(symbol)]
    if symbol in SURVEY_ROWS:
        return _survey(symbol, read)
    metrics = SEC_ROWS[symbol]
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(_sec_pair, COMPANIES[symbol], metric, read) for metric in metrics]
        return [row for job in jobs for row in job.result()]
