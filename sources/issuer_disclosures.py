"""Reviewed annual statements. Store selected numeric observations, never entire publications."""
from datetime import date, timedelta
from hashlib import sha256
import json


# The pairs follow FY2025, FY2026 order with the comparative basis from the same report.
# Publication dates are Indian local dates. Availability uses the next local midnight.
DISCLOSURES = {
    "TCS": {
        "name": "Tata Consultancy Services", "sector": "Information technology", "isin": "INE467B01029",
        "published": "2026-04-09", "currency": "INR", "unit": "INR crore", "basis": "consolidated Ind AS",
        "url": "https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/q4/IND%20AS/Consolidated.pdf",
        "metrics": {
            "revenue": ("Revenue from operations", "Consolidated Statement of Profit and Loss", "255324", "267021"),
            "net_profit": ("Profit for the year", "Consolidated Statement of Cash Flows", "48797", "49454"),
            "operating_cash_flow": ("Net cash from operating activities", "Consolidated Statement of Cash Flows", "48908", "52094"),
        },
    },
    "RELIANCE": {
        "name": "Reliance Industries", "sector": "Diversified", "isin": "INE002A01018",
        "published": "2026-04-24", "currency": "INR", "unit": "INR crore", "basis": "consolidated",
        "url": "https://www.ril.com/sites/default/files/2026-04/24042026_Media_Release_RIL_Q4_FY2025-26_Financial_and_Operational_Performance.pdf",
        "source_sha256": "2c9080813978f2377f944298e4498332ae1b032edb1e0224b2c86f03a557b915",
        "metrics": {
            "revenue": ("Gross revenue", "PDF page 1 · Consolidated Financial Highlights · row 1", "1071174", "1175919"),
            "net_profit": ("Profit after tax and share of associates and joint ventures",
                           "PDF page 1 · Consolidated Financial Highlights · row 10", "81309", "95754"),
        },
    },
    "MARUTI": {
        "name": "Maruti Suzuki India", "sector": "Automobiles", "isin": "INE585B01010",
        "published": "2026-04-28", "currency": "INR", "unit": "INR million", "basis": "consolidated Ind AS",
        "url": "https://nsearchives.nseindia.com/corporate/MARUTI_28042026145921_STxIntimation_QuickResults_31Mar2026.pdf",
        "metrics": {
            "revenue": ("Total revenue from operations", "PDF page 6 · Consolidated Audited Financial Results · row I",
                        "1529130", "1833160"),
            "net_profit": ("Profit for the period", "PDF page 6 · Consolidated Audited Financial Results · row IX",
                           "145002", "146795"),
        },
        "note": "The FY2025 comparison is as restated by the issuer following the SMG amalgamation.",
    },
    "HINDUNILVR": {
        "name": "Hindustan Unilever", "sector": "Consumer staples", "isin": "INE030A01027",
        "published": "2026-04-30", "currency": "INR", "unit": "INR crore",
        "basis": "consolidated continuing operations",
        "url": "https://www.hul.co.in/files/hul-mq-26-results.pdf",
        "metrics": {
            "revenue": ("Turnover", "Board outcome letter · consolidated continuing-operations annual turnover",
                        "60573", "63763"),
            "net_profit": ("Profit from continuing operations",
                           "Audited Consolidated Financial Results · profit from continuing operations (A)",
                           "10680", "10652"),
        },
        "note": "The comparison covers continuing operations after the Ice Cream demerger.",
    },
    "SUNPHARMA": {
        "name": "Sun Pharmaceutical Industries", "sector": "Pharmaceuticals", "isin": "INE044A01036",
        "published": "2026-05-22", "currency": "INR", "unit": "INR million", "basis": "consolidated Ind AS",
        "url": "https://sunpharma.com/wp-content/uploads/2026/05/BMOutcome22052026.pdf",
        "source_sha256": "17e71e34136c32ef1a06353ab5bdd3c8bacd631027893e06147fe6c151bd4244",
        "metrics": {
            "revenue": ("Total revenue from operations", "PDF page 18 · Consolidated Financial Results · row I",
                        "525784.4", "584620.4"),
            "net_profit": ("Net profit after non-controlling interests",
                           "PDF page 18 · Consolidated Financial Results · row XII", "109290.4", "114794.2"),
        },
    },
}

COMPANIES = {symbol: {**{key: disclosure[key] for key in ("name", "sector", "isin", "url")},
                      "filing_url": disclosure["url"], "source_type": "reviewed annual disclosure"}
             for symbol, disclosure in DISCLOSURES.items()}


def collect(symbol):
    """Return the verified statements as historical published observations."""
    disclosure = DISCLOSURES[symbol]
    published = date.fromisoformat(disclosure["published"])
    available = (published + timedelta(days=1)).isoformat() + "T00:00:00+05:30"
    accession = f"{symbol}-FY2026-{published}"
    rows = []
    for metric, (label, section, prior, current) in disclosure["metrics"].items():
        for year, value in ((2025, prior), (2026, current)):
            start, end = f"{year-1}-04-01", f"{year}-03-31"
            row = dict(symbol=symbol, entity_id=disclosure["isin"], accession=accession,
                       metric=metric, metric_label=label, value=value, period_type="duration",
                       period_start=start, period_end=end, currency=disclosure["currency"],
                       unit=disclosure["unit"], basis=disclosure["basis"])
            record = json.dumps(row, sort_keys=True)
            rows.append(dict(row, id="issuer-" + sha256(record.encode()).hexdigest(),
                             **({"source_sha256": disclosure["source_sha256"]} if "source_sha256" in disclosure else {}),
                             kind="cashflow" if metric == "operating_cash_flow" else "filing",
                             fixture=False, shareable_with_model=True,
                             title=f"{disclosure['name']} · {label} · FY{year}",
                             text=f"{disclosure['name']} reported {label.lower()} of {value} {row['unit']} "
                                  f"for the year ended {end} on a {row['basis']} basis.",
                             url=disclosure["url"], locator=f"{section} · {label} · year ended {end}",
                             observed_at=available, available_at=available, published_date=str(published),
                             timestamp_basis="Conservative availability from midnight after the publication date in India.",
                             source_excerpt=record, source_record_sha256=sha256(record.encode()).hexdigest(),
                             coverage="Reviewed FY2026 disclosure and comparative figures. "
                                      + disclosure.get("note", "Quarterly refresh is outside this source's coverage.")))
    if symbol == "TCS":
        earlier = dict(symbol=symbol, entity_id=disclosure["isin"], accession="TCS-FY2025-2025-04-10",
                       metric="revenue", metric_label="Revenue from operations", value="240893", period_type="duration",
                       period_start="2023-04-01", period_end="2024-03-31", currency="INR", unit="INR crore",
                       basis=disclosure["basis"])
        encoded = json.dumps(earlier, sort_keys=True)
        digest = sha256(encoded.encode()).hexdigest()
        rows.append(dict(earlier, id="issuer-" + digest, kind="filing", fixture=False, shareable_with_model=True,
                         title="Tata Consultancy Services · Revenue from operations · FY2024",
                         text="Tata Consultancy Services reported FY2024 consolidated revenue from operations of 240893 INR crore in its FY2025 comparative statement.",
                         url="https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2024-25/q4/IND%20AS/Consolidated.pdf",
                         locator="Consolidated Statement of Profit and Loss · revenue from operations · FY2024 comparable annual column",
                         observed_at="2025-04-11T00:00:00+05:30", available_at="2025-04-11T00:00:00+05:30",
                         published_date="2025-04-10", source_excerpt=encoded, source_record_sha256=digest,
                         coverage="Reviewed FY2025 disclosure with the FY2024 comparative figure."))
    return rows
