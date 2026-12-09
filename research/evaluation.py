"""Prospective scorekeeping. The caller supplies first-issued revisions in issuance order."""
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
from math import log

from .forecast import identifier, number


def resolve(forecast, stock, benchmark, previous=(), correction_reason=None):
    """Return a new resolution record. Unavailable evidence leaves the original event unresolved."""
    if forecast["mode"] != "live" or not forecast["performance_eligible"]:
        raise ValueError("Only prospective live events can resolve into the forward scoreboard")
    if previous and (not correction_reason or any(p["event_id"] != forecast["event_id"] for p in previous)):
        raise ValueError("A correction must belong to this event and include a reason")
    target = forecast["expected_maturity"]
    reference = forecast["reference"]
    values = {}
    status, reason = "unresolved", "Both exact-session observations are required."
    if stock and benchmark:
        try:
            for record, symbol in ((stock, reference["company"]), (benchmark, reference["benchmark"])):
                if record["session"] != target or record["symbol"] != symbol or record["fixture"] is not False:
                    raise ValueError("Resolution observations must match the exact session and instrument.")
                available = datetime.fromisoformat(record["as_of"])
                close = datetime.fromisoformat(reference.get("maturity_close_at", target + "T15:30:00+05:30"))
                if (not record["id"] or available.tzinfo is None or close.tzinfo is None or
                        close.astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat() != target or available < close):
                    raise ValueError("A resolution requires an observation available after the maturity session's close.")
            factor = number(stock["split_bonus_price_factor"])
            stock_end, index_end = number(stock["close"]), number(benchmark["close"])
            if min(factor, stock_end, index_end) <= 0 or not stock["adjustment_source_id"]:
                raise ValueError("Resolution requires positive closes and a supported corporate-action adjustment.")
            stock_return = stock_end * factor / number(reference["stock_close"]) - 1
            index_return = index_end / number(reference["benchmark_close"]) - 1
            values = {"stock_return": float(stock_return), "benchmark_return": float(index_return),
                      "outcome": int(stock_return > index_return), "stock_record": stock["id"],
                      "benchmark_record": benchmark["id"], "adjustment_source_id": stock["adjustment_source_id"]}
            status, reason = "resolved", "Exact-session price returns with ordinary dividends excluded."
        except (KeyError, ArithmeticError, ValueError, TypeError) as exc:
            reason = f"Invalid resolution observations ({exc})."
    return {"id": identifier(forecast["event_id"], len(previous), status, values, reason, correction_reason),
            "event_id": forecast["event_id"], "previous_id": previous[-1]["id"] if previous else None,
            "correction_reason": correction_reason, "status": status, "reason": reason, **values}


def scoreboard(forecasts, resolutions=()):
    first = {}
    excluded = 0
    for row in forecasts:
        if row.get("status") != "pending":
            continue
        if row.get("performance_eligible") is not True or row.get("mode") != "live":
            excluded += 1
            continue
        first.setdefault(row["event_id"], row)
    latest = {v["event_id"]: v for v in resolutions}
    scored = []
    pending = unresolved = 0
    bins = defaultdict(list)
    for event_id, row in first.items():
        record = latest.get(event_id)
        if not record:
            pending += 1
        elif record["status"] == "resolved":
            p, y = row["p_outperform"], record["outcome"]
            if not 0 <= p <= 1 or y not in (0, 1):
                raise ValueError("Invalid forecast or outcome")
            scored.append((p, y))
            bins[min(4, int(5*p))].append((p, y))
        else:
            unresolved += 1
    n = len(scored)
    eps = 1e-15
    return {"issued": len(first), "pending": pending, "resolved": n, "unresolved": unresolved,
            "fixture_excluded": excluded,
            "brier": sum((p-y)**2 for p, y in scored)/n if n else None,
            "log_loss": -sum(log(max(eps, min(1-eps, p if y else 1-p))) for p,y in scored)/n if n else None,
            "log_loss_epsilon": eps, "baseline_brier_at_half": .25 if n else None,
            "bins": [{"lower": k/5, "upper": (k+1)/5, "count": len(v),
                      "mean_probability": sum(p for p,_ in v)/len(v),
                      "event_rate": sum(y for _,y in v)/len(v)} for k,v in sorted(bins.items())],
            "method": "First eligible live revision per event. Counts omit fixtures and hypothetical branches."}
