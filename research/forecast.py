"""Pure finite-scenario calculations. Returns and probability weights are fractions."""
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json


CALCULATION_VERSION = "weighted-scenarios-v1"


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("Expected a finite number")
    try:
        parsed = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Expected a finite number") from exc
    if not parsed.is_finite():
        raise ValueError("Expected a finite number")
    return parsed


def calculate(outcomes):
    if not 2 <= len(outcomes) <= 8:
        raise ValueError("Expected two to eight mutually exclusive outcomes")
    probability = expected = loss = total = Decimal(0)
    for outcome in outcomes:
        stock = number(outcome["stock_return"])
        benchmark = number(outcome["benchmark_return"])
        weight = number(outcome["weight"])
        if min(stock, benchmark) < -1 or not 0 <= weight <= 1:
            raise ValueError("Invalid return or weight")
        if outcome["horizon_sessions"] != 20:
            raise ValueError("Incompatible horizon")
        if not outcome["assumption"] or not outcome["evidence_ids"]:
            raise ValueError("Missing assumption or evidence")
        total += weight
        probability += weight if stock > benchmark else 0
        expected += stock * weight
        loss += max(-stock, 0) * weight
    if abs(total - 1) > Decimal("1e-10"):
        raise ValueError("Outcome weights must sum to one")
    # Normalize only the permitted numerical tolerance, preserving inputs for audit.
    probability /= total
    direction = "No established edge"
    if probability > Decimal(".5"):
        direction = "Likely to outperform"
    elif probability < Decimal(".5"):
        direction = "Less likely to outperform"
    return {"p_outperform": float(probability), "expected_stock_return": float(expected / total),
            "expected_downside": float(loss / total), "direction": direction}


def identifier(*parts):
    encoded = json.dumps(parts, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return sha256(encoded.encode()).hexdigest()[:24]


def withheld(reason):
    return {"status": "withheld", "direction": "Forecast withheld", "method": "finite scenarios",
            "reason": reason, "outcomes": [], "p_outperform": None}


def event(mode, reference, outcomes, evidence_ids, scenario, version):
    session = date.fromisoformat(reference["session"])
    future = [date.fromisoformat(day) for day in reference["sessions"]]
    if len(future) < 20 or future != sorted(set(future)) or future[0] <= session:
        raise ValueError("Invalid session calendar")
    if min(number(reference["stock_close"]), number(reference["benchmark_close"])) <= 0:
        raise ValueError("Invalid reference closes")
    metrics = calculate(outcomes)
    event_id = identifier(mode, reference["company"], reference["benchmark"], session.isoformat(), 20)
    # Transfer at most ten probability points between the two groups, keeping
    # each path's return fixed. With no paths in one group, weights cannot
    # create that outcome.
    winning_paths = sum(number(path["stock_return"]) > number(path["benchmark_return"]) for path in outcomes)
    probability = Decimal(str(metrics["p_outperform"]))
    shift = Decimal(".10")
    sensitivity = {
        "method": "weight-transfer-v1", "max_weight_shift": float(shift),
        "low": float(max(0, probability - shift) if winning_paths < len(outcomes) else probability),
        "high": float(min(1, probability + shift) if winning_paths else probability),
    }
    return {**metrics, "weight_sensitivity": sensitivity, "status": "pending", "method": "finite scenarios",
            "reason": "Sum of weights where the assumed stock price return strictly exceeds the index return.",
            "event_id": event_id, "revision_id": identifier(event_id, reference, evidence_ids, outcomes, scenario, version),
            "reference": reference, "mode": mode, "horizon_sessions": 20,
            "expected_maturity": future[19].isoformat(), "outcomes": outcomes, "evidence_ids": evidence_ids,
            "definition": "Split/bonus-adjusted stock price return strictly above the NIFTY 50 price-index return; ties score zero. Ordinary dividends excluded.",
            "resolution_policy": "exact-session-v1", "calculation_version": CALCULATION_VERSION,
            "model_version": version, "validation": "judgmental, uncalibrated", "performance_eligible": mode == "live"}
