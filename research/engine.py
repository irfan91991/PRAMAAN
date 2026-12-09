"""Research coordinator for source-admitted items. Challenge text is a separate branch input."""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from .debate import debate
from .evaluation import scoreboard
from .forecast import event, identifier, withheld
from .model import Model, ModelUnavailable, run_usage
from sources.market import may_send_to_model

PROMPT_VERSION = "constrained-debate-v5"
KINDS = {"filing", "price", "benchmark", "calendar", "news", "sentiment", "valuation", "cashflow"}
TOPICS = (
    ("Business and revenue drivers", {"business"}),
    ("Reported financial results", {"filing"}),
    ("Comparable valuation", {"valuation"}),
    ("Balance sheet", {"balance_sheet"}),
    ("Operating cash flow", {"cashflow"}),
    ("Catalysts and uncertainties", {"news"}),
    ("Market observations", {"price", "benchmark"}),
    ("News coverage and sentiment", {"news", "sentiment"}),
)
SHIFT = re.compile(r"stock return\s+([+-]\d{1,2}(?:\.\d{1,2})?)\s+percentage points?\.?", re.I)
FILING_SHIFT = re.compile(r"(?:annual )?growth\s+([+-]\d{1,2}(?:\.\d{1,2})?)\s+percentage points?\.?", re.I)


def admitted(items, mode):
    selected = []
    seen = set()
    for item in items:
        if not isinstance(item, dict) or item.get("kind") not in KINDS | {"business"}:
            continue
        if not all(isinstance(item.get(key), str) and item[key].strip()
                   for key in ("id", "text", "locator", "url", "observed_at", "title")):
            continue
        if type(item.get("fixture")) is not bool or (mode != "hypothetical" and item["fixture"] != (mode == "fixture")):
            continue
        if item.get("status") in {"unverified", "quarantined", "contradicted"} or len(item["text"]) > 6000:
            continue
        if item["id"] in seen:
            continue
        selected.append(item)
        seen.add(item["id"])
    if len({i["fixture"] for i in selected}) > 1:
        raise ValueError("Mixed fixture and real input origins")
    ids = {i["id"] for i in selected}
    # Derived coverage cannot survive removal of the corpus that supports it.
    return [i for i in selected if i["kind"] != "sentiment" or
            (isinstance(i.get("source_ids"), str) and bool(i["source_ids"]) and
             set(i["source_ids"].split(",")) <= ids)]


def reference(items, fixture, symbol="INFY"):
    groups = {kind: [i for i in items if i["kind"] == kind] for kind in ("price", "benchmark", "calendar")}
    if any(len(group) != 1 for group in groups.values()):
        raise ValueError("The forecast needs an unambiguous company close, benchmark close and versioned trading calendar.")
    stock, benchmark, calendar = (groups[k][0] for k in ("price", "benchmark", "calendar"))
    session = stock["session"]
    if session != benchmark["session"] or stock.get("symbol") != symbol or benchmark.get("symbol") != "NIFTY 50":
        raise ValueError("Company and benchmark reference sessions or instruments do not match.")
    if stock.get("currency") != "INR" or benchmark.get("currency") != "points":
        raise ValueError("Reference close units must be INR for the stock and index points for NIFTY 50.")
    if not fixture and (session != calendar.get("latest_completed_session") or
                        stock.get("split_bonus_compatible") is not True or not calendar.get("calendar_version")):
        raise ValueError("The latest completed session, adjustment basis and official calendar must be verified.")
    sessions = calendar["sessions"]
    if isinstance(sessions, str):
        sessions = [day.strip() for day in sessions.split(",")]
    if not isinstance(sessions, list) or any(not isinstance(day, str) for day in sessions):
        raise ValueError("Invalid trading calendar.")
    for day in sessions:
        date.fromisoformat(day)
    if session not in sessions:
        raise ValueError("The reference date is absent from the calendar.")
    timestamps = {key: calendar[key] for key in ("next_session_close_at", "maturity_close_at") if calendar.get(key)}
    return {**timestamps,
            "company": symbol, "benchmark": "NIFTY 50", "session": session,
            "stock_close": float(stock["value"]), "benchmark_close": float(benchmark["value"]),
            "stock_source": stock["id"], "benchmark_source": benchmark["id"], "calendar_source": calendar["id"],
            "stock_price_basis": stock.get("convention"), "benchmark_price_basis": benchmark.get("convention"),
            "calendar_version": calendar.get("calendar_version", "synthetic-" + calendar["id"]),
            "sessions": [day for day in sessions if day > session]}


def active_observations(items):
    by_id = {i["id"]: i for i in items}
    replaced = set()
    for item in items:
        prior = by_id.get(item.get("supersedes"))
        if (prior and item["kind"] == prior["kind"] == "filing" and item.get("version") == "amended"
                and item["observed_at"] > prior["observed_at"] and
                all(item.get(k) is not None and item[k] == prior.get(k)
                    for k in ("metric", "currency", "unit", "basis", "period_start", "period_end"))):
            replaced.add(prior["id"])
    return [i for i in items if i["id"] not in replaced]


def annual_change(items, metric):
    rows = [i for i in items if i["kind"] == "filing" and i.get("metric") == metric
            and all(i.get(k) for k in ("period_end", "period_start", "value", "currency", "unit", "basis"))]
    if len(rows) < 2:
        return None
    rows.sort(key=lambda r: r["period_end"])
    current = rows[-1]
    try:
        current_end = date.fromisoformat(current["period_end"])
        current_start = date.fromisoformat(current["period_start"])
        comparisons = [r for r in rows if date.fromisoformat(r["period_end"]) ==
                       current_end.replace(year=current_end.year - 1) and
                       date.fromisoformat(r["period_start"]) == current_start.replace(year=current_start.year - 1)
                       and all(r.get(k) == current.get(k) for k in (
                           "basis", "unit", "currency", "symbol", "entity_id", "cik", "metric_label"))]
        if len(comparisons) != 1 or sum(r["period_end"] == current["period_end"] for r in rows) != 1:
            return None
        prior = comparisons[0]
        old, new = (Decimal(str(r["value"])) for r in (prior, current))
        if not (old.is_finite() and new.is_finite() and old > 0 and new >= 0):
            return None
        change = ((new - old) / old) * 100
    except (ValueError, InvalidOperation, ArithmeticError):
        return None
    ids = [prior["id"], current["id"]]
    name = current.get("metric_label") or metric.replace("_", " ").capitalize()
    return {"id": identifier(metric.replace("_", "-") + "-yoy-v1", ids, str(change)), "type": "DERIVED_VALUE",
            "text": (f"{name} changed by {change:+.2f}% from the period ended {prior['period_end']} "
                     f"to {current['period_end']} on a {current['basis']} basis."),
            "evidence_id": current["id"], "evidence_ids": ids, "locator": current["locator"],
            "calculation": {"formula": "100 × (current − prior) / prior", "current": str(new), "prior": str(old),
                            "input_unit": current["unit"], "output_unit": "percent", "value": str(change)}}


def filing_outlook(items, symbol, as_of, scenario=None):
    """Project an annual filing metric from two comparable published periods."""
    if not as_of:
        return None
    cutoff = datetime.fromisoformat(as_of).astimezone(ZoneInfo("Asia/Kolkata")).date()
    annual = []
    for row in items:
        if not row.get("fixture") and row["kind"] == "filing" and row.get("period_start") and row.get("period_end"):
            try:
                start, end = (date.fromisoformat(row[key]) for key in ("period_start", "period_end"))
            except ValueError:
                continue
            if 360 <= (end - start).days <= 371 and end <= cutoff:
                annual.append(row)
    by_id = {row["id"]: row for row in annual}
    for metric in ("revenue", "net_interest_revenue", "net_profit"):
        change = annual_change(annual, metric)
        if change is None:
            continue
        prior, current = (by_id[key] for key in change["evidence_ids"])
        try:
            base_end = date.fromisoformat(current["period_end"])
            target_end = base_end.replace(year=cutoff.year)
            if target_end <= cutoff:
                target_end = base_end.replace(year=cutoff.year + 1)
            years = target_end.year - base_end.year
            target_start = date.fromisoformat(current["period_start"]).replace(
                year=date.fromisoformat(current["period_start"]).year + years)
        except ValueError:
            continue
        if not 1 <= years <= 3:
            continue
        recent = Decimal(current["value"])
        historical = Decimal(change["calculation"]["value"]) / 100
        match = FILING_SHIFT.fullmatch(scenario.strip()) if scenario else None
        applied = historical + Decimal(match.group(1)) / 100 if match else historical
        identity = {key: current[key] for key in ("metric", "basis", "unit", "currency")}
        label = current.get("metric_label") or metric.replace("_", " ").capitalize()
        track = dict(symbol=symbol, **identity, metric_label=label, reference_end=current["period_end"],
                     prior_end=prior["period_end"], target_start=str(target_start), target_end=str(target_end), years=years,
                     latest_value=str(recent), prior_value=prior["value"], historical_growth=float(historical),
                     applied_growth=float(applied), projected_value=str(recent * (1 + applied) ** years) if applied >= -1 else None,
                     scenario_applied=bool(match), evidence_ids=change["evidence_ids"], method="repeat-annual-growth-v1")
        track["event_id"] = identifier("filing-outlook-v1", symbol, identity, current["period_end"], str(target_end))
        past = annual_change([row for row in annual if row["period_end"] <= prior["period_end"]], metric)
        if past and past["evidence_ids"][-1] == prior["id"] and recent > 0:
            previous_actual = Decimal(prior["value"])
            previous_growth = Decimal(past["calculation"]["value"]) / 100
            projected = previous_actual * (1 + previous_growth)
            track["historical_check"] = dict(period_end=current["period_end"], projected_value=str(projected),
                                              reported_value=str(recent), error=float((projected - recent) / recent),
                                              evidence_ids=[*past["evidence_ids"], current["id"]])
        return track
    return None


def financial_ratios(items):
    """Pair statement rows only within the same issuer, reporting basis and filing vintage."""
    ratios = [
        ("operating_cash_flow", "net_profit", "cashflow", "filing", "duration"),
        ("current_assets", "current_liabilities", "filing", "filing", "instant"),
    ]
    claims = []
    for top, bottom, top_kind, bottom_kind, period_type in ratios:
        groups = {}
        for row in items:
            metric = row.get("metric")
            if (row["kind"], metric) not in {(top_kind, top), (bottom_kind, bottom)}:
                continue
            fields = ("accession", "period_end", "basis", "currency", "unit")
            if period_type == "duration":
                if row.get("period_type", "duration") != "duration":
                    continue
                fields += ("period_start",)
            elif row.get("period_type") != "instant" or row.get("period_start"):
                continue
            key = (row.get("cik") or row.get("entity_id"), *(row.get(field) for field in fields))
            if all(key):
                groups.setdefault(key, {}).setdefault(metric, []).append(row)
        for group in groups.values():
            if len(group.get(top, [])) != 1 or len(group.get(bottom, [])) != 1:
                continue
            first, second = group[top][0], group[bottom][0]
            try:
                numerator, denominator = (Decimal(str(r.get("value"))) for r in (first, second))
                if not numerator.is_finite() or not denominator.is_finite() or denominator <= 0:
                    continue
                value = numerator / denominator
                end = first["period_end"]
                if period_type == "duration":
                    value *= 100
                    description = f"Operating cash flow was {value:.2f}% of net profit for the period ended {end}."
                    formula, unit = "100 × operating cash flow / net profit", "percent"
                else:
                    description = f"At {end}, current assets were {value:.2f} times current liabilities."
                    formula, unit = "current assets / current liabilities", "times"
            except ArithmeticError:
                continue
            ids = [first["id"], second["id"]]
            claims.append({"id": identifier(top, bottom, "ratio-v1", ids, str(value)), "type": "DERIVED_VALUE",
                           "text": description, "evidence_id": first["id"], "evidence_ids": ids,
                           "locator": first["locator"], "calculation": {"formula": formula, top: str(numerator),
                               bottom: str(denominator), "input_unit": first["unit"], "output_unit": unit,
                               "value": str(value)}})
    return claims


def claims_for(items):
    claims = []
    for item in items:
        if item["kind"] == "calendar":
            continue
        category = {"filing": "REPORTED_FACT", "news": "ATTRIBUTED_REPORT", "sentiment": "DERIVED_VALUE",
                    "price": "OBSERVED_VALUE", "benchmark": "OBSERVED_VALUE"}.get(item["kind"], "REPORTED_FACT")
        claims.append({"id": identifier(category, item["id"], item["text"]), "type": category, "text": item["text"],
                       "evidence_id": item["id"], "locator": item["locator"]})
    for metric in ("revenue", "net_interest_revenue", "net_profit"):
        derived = annual_change(items, metric)
        if derived:
            claims.append(derived)
    claims.extend(financial_ratios(items))
    return claims


def analyze(items, mode, scenario=None, *, verify_fixture_model=False, symbol="INFY", as_of=None):
    if verify_fixture_model and mode != "fixture":
        raise ValueError("Live model verification uses isolated fixture mode")
    if mode not in {"live", "fixture", "hypothetical"}:
        raise ValueError("Unsupported research mode")
    if mode == "hypothetical":
        if not isinstance(scenario, str) or not scenario.strip() or len(scenario) > 12000:
            raise ValueError("A bounded hypothetical premise is required")
    elif scenario is not None:
        raise ValueError("A scenario premise requires an isolated hypothetical branch")
    company_items = [i for i in items if isinstance(i, dict) and (i.get("symbol") in (None, symbol) or
             i.get("kind") == "benchmark" and i.get("symbol") == "NIFTY 50") and
             (symbol == "INFY" or i.get("kind") in {"benchmark", "calendar"} or i.get("symbol") == symbol)]
    items = active_observations(admitted(company_items, mode))
    fixture = bool(items) and all(i["fixture"] for i in items)
    claims = claims_for(items)
    outlook = filing_outlook(items, symbol, as_of, scenario) if not fixture else None
    model = None
    dossier = []
    for topic, kinds in TOPICS:
        ids = [i["id"] for i in items if i["kind"] in kinds or (topic == "Balance sheet" and
               i.get("metric") in {"current_assets", "current_liabilities"} and i["kind"] == "filing")]
        dossier.append({"topic": topic, "evidence_ids": ids, "status": "sources available" if ids else "missing"})
    limitations = ["Scenario returns and weights are judgments. Forward performance has not been measured."]
    model_status = "fixture adapter" if mode == "fixture" or fixture else "unavailable"
    result = {"status": "degraded", "mode": mode, "model_status": model_status, "prompt_version": PROMPT_VERSION,
              "claims": claims, "dossier": dossier, "analysts": [], "cross_examination": [], "scenario_premise": scenario,
              "judge": {"thesis": "The desk could not complete a supported thesis.", "objection": "Independent synthesis is unavailable.",
                        "change_condition": "Restore the missing source or model and run again.", "evidence_ids": []},
              "limitations": limitations, "model_calls": []}
    if outlook:
        result["filing_outlook"] = outlook
    try:
        # A bulletin can support a coverage discussion while the filing is missing.
        # Keep news and tone out of prospective forecast premises.
        financial_inputs = {i["kind"] for i in items}
        forecast_inputs_available = {"filing", "price", "benchmark", "calendar"} <= financial_inputs
        withheld_market_context = False
        debate_items = [i for i in items if i["kind"] != "calendar" and
                        (fixture or not forecast_inputs_available or i["kind"] not in {"news", "sentiment"})]
        if verify_fixture_model or (not fixture and mode != "fixture"):
            model = Model()
            # Require connector-specific permission for external model processing.
            debate_items = [i for i in debate_items if i.get("shareable_with_model") is True and may_send_to_model(i)]
            withheld_market_context = forecast_inputs_available and not any(
                i["kind"] in {"price", "benchmark"} for i in debate_items)
            if withheld_market_context:
                limitations.append("The server uses the market reference locally. The market analyst could not inspect the closes.")
        if not debate_items:
            raise ValueError("No admissible source passages are available to the research adapter.")
        context = [{k: i[k] for k in ("id", "kind", "text")} for i in debate_items]
        developments = [record for item, record in zip(debate_items, context)
                        if item["kind"] == "filing" and item.get("reviewed_development") is True]
        growth = next((c for c in claims if "prior" in c.get("calculation", {})), None)
        cash_claims = [c for c in claims if "operating_cash_flow" in c.get("calculation", {})]
        ends = {i["id"]: i.get("period_end", "") for i in debate_items}
        latest_cash = max(cash_claims, key=lambda c: ends.get(c["evidence_id"], ""), default=None)
        analysts, cross, judge, outcomes = debate(context, scenario, model, growth if model else None,
                                                   latest_cash if model else None, developments)
        if fixture and model is None:
            change = Decimal(growth["calculation"]["value"]) if growth else None
            weights = [.50, .15, .35]
            assumption = "No comparable revenue change establishes an edge in this fixture."
            if change is not None and change > 0:
                weights = [.55, .15, .30]
                assumption = "The fixture gives demand recovery more weight when comparable sales grow."
            elif change is not None and change < 0:
                weights = [.35, .15, .50]
                assumption = "The fixture gives the downside case more weight when comparable sales fall."
            explanation = (growth["text"] + " ") if growth else ""
            judge["thesis"] = explanation + assumption
            judge["evidence_ids"] = list(dict.fromkeys(judge["evidence_ids"] + (growth["evidence_ids"] if growth else [])))
            for outcome, weight in zip(outcomes, weights):
                outcome["weight"] = weight
                outcome["weight_assumption"] = assumption
                outcome["evidence_ids"] = judge["evidence_ids"]
        result.update(analysts=analysts, cross_examination=cross, judge=judge,
                      model_status=model.name if model else "deterministic fixture adapter")
        if any(not a["evidence_ids"] and not (a["role"] == "Market analyst" and
               (withheld_market_context or not forecast_inputs_available))
               for a in analysts):
            raise ValueError("An analyst lacks admissible evidence for its lens.")
        if not any(i["kind"] == "filing" for i in debate_items):
            raise ValueError("A forecast needs a verified company filing.")
        ref = reference(items, fixture, symbol)
        if fixture and model is None and scenario is not None:
            shift = SHIFT.fullmatch(scenario.strip())
            if not shift:
                raise ValueError("The fixture retains the hypothetical premise but needs an explicit return assumption "
                                 "to quantify it, for example “stock return -5 percentage points”.")
            delta = float(shift.group(1)) / 100
            for outcome in outcomes:
                outcome["stock_return"] = round(outcome["stock_return"] + delta, 8)
                outcome["assumption"] += f" Branch assumption shifts the stock return by {shift.group(1)} percentage points."
            result["judge"] = {**judge, "thesis": judge["thesis"] + " The hypothetical return shift changes each company outcome."}
        ids = [i["id"] for i in items]
        result["forecast"] = event(mode, ref, outcomes, ids, scenario, result["model_status"] + "/" + PROMPT_VERSION)
        result["status"] = "fixture" if fixture else "succeeded"
    except ModelUnavailable as exc:
        result["model_status"] = "unavailable"
        result["forecast"] = withheld(str(exc))
        limitations.append(str(exc))
    except (KeyError, ValueError, InvalidOperation, ArithmeticError) as exc:
        reason = "A required reference field is unavailable." if isinstance(exc, KeyError) else str(exc)
        result["forecast"] = withheld(reason)
        limitations.append(reason)
    finally:
        if model:
            result["model_calls"] = model.log
            result["model_usage"] = run_usage(model.log)
    forecast = result["forecast"]
    if outlook and forecast["status"] == "withheld":
        if not result["judge"]["evidence_ids"]:
            result["judge"] = dict(thesis="The filing outlook carries the latest comparable annual change forward.",
                                   objection="One annual change can reflect a temporary factor.",
                                   change_condition="Revisit when the next comparable statement is published.",
                                   evidence_ids=outlook["evidence_ids"])
        if model and result["analysts"]:
            result["status"] = "succeeded"
    eligible = ((fixture or symbol == "INFY") and forecast["status"] == "pending" and forecast["expected_stock_return"] > 0
                and forecast["expected_downside"] < .03 and forecast["p_outperform"] > .5)
    reason = ("Positive modeled return, an outperformance edge and expected downside below the 3% screening threshold. "
              "The account must still pass position, liquidity and stress checks." if eligible else
              "Track the company through its next annual filing. The outlook does not set a paper order." if outlook and forecast["status"] == "withheld" else
              forecast["reason"] if forecast["status"] == "withheld" else
              "Live paper execution is currently scoped to Infosys." if not fixture and symbol != "INFY" else
              "The assumed return, relative edge or modeled downside does not clear the research screen.")
    result["risk"] = {"action": "PROPOSE" if eligible else "NO_ACTION", "reason": reason,
                      "stage": "research eligibility", "policy_version": "research-screen-v1"}
    result["scoreboard"] = scoreboard([forecast])
    return result
