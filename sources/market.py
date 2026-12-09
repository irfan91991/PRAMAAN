"""Read a current reference snapshot from an operator-controlled, licensed feed."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
import re
import stat
from urllib.parse import urlsplit

from .company_filings import COMPANIES


INDIA = timezone(timedelta(hours=5, minutes=30))
SHARED_PRODUCTS = {"NIFTY 50:PRICE", "XNSE:EQUITY_CALENDAR"}
PRODUCTS = SHARED_PRODUCTS | {"XNSE:INFY:EQ"}
REQUIRED_USES = {"current_session", "public_display", "retained_report_display", "research_storage", "paper_simulation"}
MAX_BYTES = 128 * 1024


class MarketUnavailable(ValueError):
    pass


def _require(condition, message):
    if not condition:
        raise MarketUnavailable(message)


def _object(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, "Duplicate market input field")
        result[key] = value
    return result


def _read_file(path):
    # A misplaced FIFO or device must not block a research worker.
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(fd)
        _require(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_BYTES, "Invalid market input file")
        raw = handle.read(MAX_BYTES + 1)
    _require(0 < len(raw) <= MAX_BYTES, "Market input exceeds the size limit or is empty")
    obj = json.loads(raw, object_pairs_hook=_object)
    _require(isinstance(obj, dict), "Expected a market input object")
    return obj, hashlib.sha256(raw).hexdigest()


def _text(value):
    _require(isinstance(value, str) and 0 < len(value.strip()) <= 240 and value.isprintable(),
             "Invalid market source identifier or locator")
    return value


def _instant(value):
    _require(isinstance(value, str) and len(value) <= 40, "Invalid market timestamp")
    t = datetime.fromisoformat(value)
    _require(t.utcoffset() is not None, "Market timestamps must include a timezone")
    return t


def _stamp(instant):
    return instant.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _policy(policy, now, symbol="INFY"):
    _require(policy["schema"] == "market-rights-v1" and _instant(policy["valid_from"]) <= now < _instant(policy["valid_until"]),
             "Market data rights are inactive")
    products = SHARED_PRODUCTS | {f"XNSE:{symbol}:EQ"}
    _require(products <= set(policy["products"]) and REQUIRED_USES <= set(policy["uses"]),
             "Market rights do not cover all required products and uses")
    _text(policy["agreement_ref"])
    _text(policy["provider"])
    host = _text(policy["source_host"])
    _require(re.fullmatch(r"[a-z0-9.-]+", host) and "." in host, "Invalid market source hostname")
    if "external_model_processing" in policy["uses"]:
        recipients = policy.get("model_recipients")
        _require(isinstance(recipients, list) and bool(recipients) and set(recipients) <= {"gemini", "openai"},
                 "External processing requires named model providers")


def _source(record, host):
    ref = urlsplit(_text(record["url"]))
    _require(ref.scheme == "https" and ref.netloc == host and not ref.query and not ref.fragment,
             "Market source link must use its approved HTTPS host without credentials or tokens")
    _text(record["locator"])
    _require(record["fixture"] is False, "Synthetic data cannot enter a live reference")


def _calendar(calendar, now, produced):
    _require(calendar["exchange"] == "XNSE" and calendar["segment"] == "EQ" and
             calendar["timezone"] == "Asia/Kolkata", "Wrong exchange calendar")
    _text(calendar["version"])
    available = _instant(calendar["available_at"])
    _require(available <= produced, "Calendar was unavailable at bundle publication")
    days = calendar["days"]
    _require(isinstance(days, list) and 21 <= len(days) <= 120, "Invalid calendar length")
    sessions = []
    closes = {}
    previous = None
    for day in days:
        day_date = date.fromisoformat(day["date"])
        _require(day_date.isoformat() == day["date"] and
                 (previous is None or day_date == previous + timedelta(days=1)), "Incomplete exchange calendar")
        previous = day_date
        if day["close_at"] is None:
            continue
        close = _instant(day["close_at"])
        _require(close.astimezone(INDIA).date() == day_date, "Session close falls outside the local trading date")
        sessions.append(day["date"])
        closes[day["date"]] = close
    local_day = now.astimezone(INDIA).date().isoformat()
    _require(days[0]["date"] <= local_day <= days[-1]["date"], "Exchange calendar does not cover the current date")
    completed = [s for s in sessions if closes[s] <= now]
    _require(completed and len(sessions) - len(completed) >= 20, "Incomplete 20-session calendar horizon")
    latest = completed[-1]
    _require(calendar["latest_completed_session"] == latest, "Incorrect latest completed session")
    target = sessions[len(completed) + 19]
    return sessions, latest, closes[latest], available, closes[sessions[len(completed)]], closes[target]


def _snapshot(policy, bundle, sha, now, symbol):
    _policy(policy, now, symbol)
    _require(bundle["schema"] == "market-reference-v1" and bundle["kind"] == "observed" and bundle["fixture"] is False
             and (bundle["provider"], bundle["agreement_ref"]) == (policy["provider"], policy["agreement_ref"]),
             "Unexpected market bundle origin or agreement")
    produced = _instant(bundle["produced_at"])
    _require(now - timedelta(hours=24) <= produced <= now, "Stale or future market bundle")
    cal = bundle["calendar"]
    if "stocks" in bundle:
        _require("stock" not in bundle, "Choose one stock format, stock or stocks.")
        stocks = bundle["stocks"]
        _require(isinstance(stocks, dict) and symbol in stocks, f"Market bundle has no close for {symbol}.")
        stock = stocks[symbol]
    else:
        stock = bundle.get("stock")
        _require(isinstance(stock, dict) and stock.get("symbol") == symbol, f"Market bundle has no close for {symbol}.")
    benchmark = bundle["benchmark"]
    for record in (cal, stock, benchmark):
        _source(record, policy["source_host"])
    sessions, latest, close, calendar_available, next_close, maturity_close = _calendar(cal, now, produced)
    recipients = sorted(set(policy.get("model_recipients", []))) if "external_model_processing" in policy["uses"] else []
    common = dict(fixture=False, provider=policy["provider"], agreement_ref=policy["agreement_ref"],
                  market_rights_schema="market-rights-v1", source_host=policy["source_host"],
                  permission_scopes=sorted(set(policy["uses"]) & (REQUIRED_USES | {"external_model_processing"})),
                  approval_valid_until=policy["valid_until"], model_recipients=recipients,
                  source_sha256=sha, retrieved_at=_stamp(now), bundle_produced_at=_stamp(produced), market_symbol=symbol,
                  shareable_with_model=os.getenv("PRAMAAN_MODEL_PROVIDER", "gemini").lower().strip() in recipients)
    result = []
    def evidence(kind, record, **fields):
        canonical = json.dumps([kind, policy["provider"], record], sort_keys=True, separators=(",", ":"), allow_nan=False)
        return dict(common, kind=kind, id="market-" + hashlib.sha256(canonical.encode()).hexdigest(),
                    url=record["url"], locator=record["locator"], **fields)

    for row, kind, ticker, unit, convention in (
        (stock, "price", symbol, "INR", "official unadjusted close"),
        (benchmark, "benchmark", "NIFTY 50", "points", "price index close"),
    ):
        _require((row["symbol"], row["unit"], row["convention"], row["session"]) ==
                 (ticker, unit, convention, latest), "Incorrect market instrument, units, convention or session")
        if kind == "price":
            _require(row["exchange"] == "XNSE" and row["series"] == "EQ" and
                     row["isin"] == COMPANIES[symbol]["isin"] and row["adjustment_basis"] == "split_bonus_factors_at_resolution",
                     "Incorrect stock identity or adjustment basis")
        else:
            _require(row["administrator"] == "NSE Indices Limited", "Incorrect benchmark administrator")
        observed, available = _instant(row["observed_at"]), _instant(row["available_at"])
        _require(observed == close and close <= available <= produced, "Market close or availability time mismatch")
        raw_value = row["value"]
        _require(isinstance(raw_value, str) and re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,8})?", raw_value)
                 and Decimal(raw_value) > 0, "Invalid market close")
        identity = ({"exchange": row["exchange"], "series": row["series"], "isin": row["isin"],
                     "adjustment_basis": row["adjustment_basis"]} if kind == "price" else
                    {"administrator": row["administrator"]})
        result.append(evidence(kind, row, title=f"{ticker} · {convention}",
            text=f"{ticker} closed at {raw_value} {unit} for {latest}.", symbol=ticker, currency=unit,
            convention=convention, session=latest, value=raw_value, observed_at=_stamp(observed),
            available_at=_stamp(available), split_bonus_compatible=kind == "price", **identity))
    result.append(evidence("calendar", cal, title="NSE equities session calendar",
        text=f"The {cal['version']} equities calendar identifies {latest} as the latest completed session.",
        observed_at=_stamp(calendar_available), available_at=_stamp(calendar_available), sessions=sessions,
        latest_completed_session=latest, calendar_version=cal["version"], next_session_close_at=_stamp(next_close),
        maturity_close_at=_stamp(maturity_close)))
    return result


def may_send_to_model(item, now=None):
    """Honor current permissions before reusing market inputs on a frozen branch."""
    if item.get("market_rights_schema") != "market-rights-v1":
        return True
    if item.get("shareable_with_model") is not True:
        return False
    try:
        policy, _ = _read_file(os.environ["PRAMAAN_MARKET_POLICY_FILE"])
        _policy(policy, now or datetime.now(timezone.utc), item.get("market_symbol", "INFY"))
        recipient = os.getenv("PRAMAAN_MODEL_PROVIDER", "gemini").lower().strip()
        return ("external_model_processing" in policy["uses"] and
                recipient in policy["model_recipients"] and recipient in item.get("model_recipients", []) and
                all(item.get(k) == policy[k] for k in ("provider", "agreement_ref", "source_host")))
    except (OSError, ValueError, KeyError, TypeError, RecursionError, OverflowError, AttributeError):
        return False


def collect_reference(now=None, *, symbol="INFY"):
    """All three records are admitted together. Paths are set only in server configuration."""
    _require(symbol in COMPANIES, "Unsupported market instrument")
    policy_file = os.getenv("PRAMAAN_MARKET_POLICY_FILE")
    bundle_file = os.getenv("PRAMAAN_MARKET_BUNDLE_FILE")
    if not (policy_file and bundle_file):
        raise MarketUnavailable("Market and benchmark withheld. No authorized market provider is configured.")
    try:
        policy, _ = _read_file(policy_file)
        bundle, sha = _read_file(bundle_file)
        return _snapshot(policy, bundle, sha, now or datetime.now(timezone.utc), symbol)
    except MarketUnavailable:
        raise
    except (OSError, ValueError, KeyError, TypeError, RecursionError, OverflowError, AttributeError):
        raise MarketUnavailable("Market reference withheld. Invalid or unreadable operator inputs.") from None
