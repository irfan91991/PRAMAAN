"""Isolated fixture portfolio with instrument-level marks and shared cash. All cash and prices use integer paise."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json

from sources.company_filings import COMPANIES

from . import storage

DEPOSIT = 100_000_000
POLICY = "paper-infy-v1"
POSITION_CAP = {POLICY: 10, "paper-infy-cautious-v1": 5}
IST = timezone(timedelta(hours=5, minutes=30))
# The three FIX symbols are synthetic instruments reserved for the basket rehearsal.
RISK_SECTORS = {"Information technology": "Technology", "Banking": "Financials"}
SECTORS = {symbol: RISK_SECTORS.get(row["sector"], row["sector"]) for symbol, row in COMPANIES.items()}
SECTORS.update({"FIX-IT-B": "Technology", "FIX-IT-C": "Technology", "FIX-BANK": "Financials"})
MARK_WINDOW = timedelta(minutes=3)


def amounts(side, qty, mark):
    # Ten basis points adverse slippage, plus five basis points transaction cost.
    slip = (mark + 999) // 1000
    price = mark + slip if side == "buy" else mark - slip
    fee = (price * qty * 5 + 9999) // 10000
    return price, fee, (-price * qty if side == "buy" else price * qty) - fee


def instant(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("market_timestamp_needs_offset")
    return parsed.astimezone(IST)


def positive_integer(value):
    return type(value) is int and 0 < value <= 1_000_000_000


def account_state(db, account, symbol="INFY"):
    if symbol not in SECTORS:
        raise ValueError("unknown_fixture_instrument")
    row = db.execute("SELECT a.*, r.mode, r.status, r.parent_id FROM sim_accounts a JOIN runs r "
                     "ON r.id=a.id WHERE a.id=?", (account,)).fetchone()
    if not row or row["mode"] != "fixture" or row["parent_id"] is not None:
        raise ValueError("invalid_fixture_account")
    risk = db.execute("SELECT * FROM sim_risk WHERE account=?", (account,)).fetchone()
    if not risk:
        # Restore cost basis for pre-migration accounts from committed fills in version order.
        qty = basis = 0
        observed = None
        for fill_row in db.execute("SELECT f.* FROM sim_fills f JOIN sim_orders o ON o.id=f.order_id "
                                   "WHERE o.account=? AND o.symbol='INFY' ORDER BY f.version", (account,)):
            delta = fill_row["quantity_delta"]
            basis = basis - fill_row["cash_delta"] if delta > 0 else basis - basis * -delta // qty
            qty += delta
            observed = fill_row["observed"]
        risk = dict(policy=POLICY, basis_paise=basis, last_observed=observed, halt_reason=None)
    state = {**dict(row), **dict(risk)}
    positions = {r["symbol"]: dict(r) for r in db.execute(
        "SELECT * FROM sim_positions WHERE account=? ORDER BY symbol", (account,))}
    # Accounts issued before instrument-level positions were added only ever held INFY.
    positions.setdefault("INFY", {k: state[k] for k in ("qty", "mark", "basis_paise", "last_observed")})
    position = positions.setdefault(symbol, dict(qty=0, mark=0, basis_paise=0, last_observed=None))
    return {**state, **position, "symbol": symbol, "positions": positions}


def store_position(db, account, qty, mark, basis, observed):
    db.execute("INSERT INTO sim_positions(account,symbol,qty,mark,basis_paise,last_observed) VALUES(?,?,?,?,?,?) "
               "ON CONFLICT(account,symbol) DO UPDATE SET qty=excluded.qty,mark=excluded.mark,"
               "basis_paise=excluded.basis_paise,last_observed=excluded.last_observed",
               (account["id"],account["symbol"],qty,mark,basis,observed))
    # Preserve the original INFY columns for older snapshots and read-only reporting tools.
    if account["symbol"] == "INFY":
        db.execute("UPDATE sim_accounts SET qty=?,mark=? WHERE id=?", (qty,mark,account["id"]))
        infy_basis, infy_observed = basis, observed
    else:
        infy = account["positions"]["INFY"]
        infy_basis, infy_observed = infy["basis_paise"], infy["last_observed"]
    db.execute("INSERT INTO sim_risk VALUES(?,?,?,?,?) ON CONFLICT(account) DO UPDATE SET "
               "policy=excluded.policy,basis_paise=excluded.basis_paise,"
               "last_observed=excluded.last_observed,halt_reason=excluded.halt_reason",
               (account["id"], account["policy"], infy_basis, infy_observed, account["halt_reason"]))


def latest_event(db, account):
    times = [db.execute("SELECT observed FROM sim_events WHERE account=? ORDER BY version DESC LIMIT 1",
                        (account,)).fetchone(),
             db.execute("SELECT f.observed FROM sim_fills f JOIN sim_orders o ON o.id=f.order_id "
                        "WHERE o.account=? ORDER BY f.version DESC LIMIT 1", (account,)).fetchone()]
    times.extend(db.execute("SELECT last_observed FROM sim_positions WHERE account=? AND last_observed IS NOT NULL",
                            (account,)))
    return max((instant(row[0]) for row in times if row), default=None)


def exposures(account, qty, mark):
    values = {s: p["qty"] * p["mark"] for s,p in account["positions"].items() if p["qty"]}
    values[account["symbol"]] = qty * mark
    return values


def sector_values(values):
    result = {}
    for symbol, value in values.items():
        sector = SECTORS[symbol]
        result[sector] = result.get(sector, 0) + value
    return result


def fresh_marks(account, when, refreshed_symbol=None):
    return all(symbol == refreshed_symbol or not pos["qty"] or
               (pos["last_observed"] and timedelta(0) <= when - instant(pos["last_observed"]) <= MARK_WINDOW)
               for symbol,pos in account["positions"].items())


def valuation(account, cash, qty, mark):
    nav = cash + sum(exposures(account, qty, mark).values())
    peak = max(nav, account["peak"])
    return peak, bool(account["defensive"] or nav * 100 <= peak * 92)


def stress_amounts(values):
    # Values are paise; return paise times percent, keeping risk decisions in integers.
    sectors = sector_values(values)
    invested = sum(values.values())
    largest = max(values.values(), default=0)
    tech = sectors.get("Technology", 0)
    financials = sectors.get("Financials", 0)
    return {"Broad decline": invested * 15, "Technology decline": tech * 25,
            "Financials decline": financials * 25, "Company gap": largest * 40,
            "Demand slowdown": tech * 20 + financials * 10, "Illiquidity haircut": largest * 30}


def stress_inr(values):
    return {name: amount / 10_000 for name, amount in stress_amounts(values).items()}


def checks(account, side, qty, mark, volume, turnover, when):
    price, _, change = amounts(side, qty, mark)
    after_qty = account["qty"] + (qty if side == "buy" else -qty)
    after_cash = account["cash"] + change
    values = exposures(account, after_qty, mark)
    nav = sum(values.values()) + after_cash
    reducing = side == "sell" and 0 <= after_qty < account["qty"]
    return {"whole_shares": type(qty) is int and qty > 0, "ownership": after_qty >= 0, "positive_fill_price": price > 0,
            "cash": after_cash >= 0, "cash_floor": reducing or after_cash * 10 >= nav,
            "position_cap": reducing or max(values.values()) * 100 <= nav * POSITION_CAP[account["policy"]],
            "sector_cap": reducing or max(sector_values(values).values()) * 4 <= nav,
            "stress_budget": reducing or max(stress_amounts(values).values()) <= nav * 6,
            "portfolio_marks_fresh": fresh_marks(account, when, account["symbol"]),
            "defensive": reducing or not account["defensive"], "liquidity": qty * 100 <= volume,
            "action_data_clear": not account.get("halt_reason"),
            "turnover": reducing or (turnover + qty * price) * 4 <= nav}


def propose(account, proposal, side, qty, mark, volume, created, expiry, *, symbol="INFY"):
    if (side not in {"buy","sell"} or not positive_integer(qty) or not positive_integer(mark)
            or type(volume) is not int or volume < 0 or not isinstance(proposal,str) or not proposal.strip()
            or instant(created) > instant(expiry)):
        raise ValueError("invalid_order")
    order_id = sha256(f"{account}|{proposal}".encode()).hexdigest()[:24]
    with storage.database() as db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT * FROM sim_orders WHERE id=?", (order_id,)).fetchone()
        if prior:
            if (side,qty,created,expiry,symbol) != (prior["side"],prior["quantity"],prior["created"],prior["expiry"],prior["symbol"]):
                raise ValueError("proposal_conflict")
            terms = db.execute("SELECT approval_mark,approval_volume FROM sim_order_terms WHERE order_id=?",
                               (order_id,)).fetchone()
            if terms and (terms["approval_mark"],terms["approval_volume"]) != (mark, volume):
                raise ValueError("proposal_conflict")
            return order_id
        a = account_state(db, account, symbol)
        if a["status"] not in {"queued","running"}:
            raise ValueError("inactive_replay")
        last_event = latest_event(db, account)
        if ((a["last_observed"] and instant(created) < instant(a["last_observed"])) or
                (last_event and instant(created) < last_event)):
            raise ValueError("stale_proposal")
        pending = db.execute("SELECT 1 FROM sim_orders WHERE account=? AND status='pending'",(account,)).fetchone()
        when = instant(created)
        approval_state = a
        if fresh_marks(a, when, symbol):
            _, defensive = valuation(a, a["cash"], a["qty"], mark)
            approval_state = dict(a, defensive=defensive)
        rules = checks(approval_state,side,qty,mark,volume,session_turnover(db,account,created),when)
        rules["pending_commitments_clear"] = pending is None
        status = "pending" if all(rules.values()) else "rejected"
        db.execute("INSERT INTO sim_orders(id,account,proposal,side,quantity,created,expiry,status,checks,symbol) VALUES(?,?,?,?,?,?,?,?,?,?)",(order_id,account,proposal,side,qty,created,expiry,status,json.dumps(rules),symbol))
        proposed_qty = a["qty"] + (qty if side == "buy" else -qty)
        approval = dict(checks=rules, stress_before_inr=stress_inr(exposures(a,a["qty"],mark)),
                        stress_after_inr=stress_inr(exposures(a,proposed_qty,mark)) if proposed_qty >= 0 else None)
        db.execute("INSERT INTO sim_order_terms VALUES(?,?,?,?,NULL,?)",
                   (order_id,mark,volume,a["policy"],json.dumps(approval)))
    return order_id


def session_turnover(db,account,observed):
    return db.execute("SELECT COALESCE(SUM(ABS(f.quantity_delta)*f.price),0) FROM sim_fills f JOIN sim_orders o ON o.id=f.order_id WHERE o.account=? AND substr(f.observed,1,10)=?", (account,instant(observed).date().isoformat())).fetchone()[0]


def fill(order_id, mark, volume, observed, received, session_open, session_close, *, symbol="INFY"):
    with storage.database() as db:
        db.execute("BEGIN IMMEDIATE")
        order = db.execute("SELECT * FROM sim_orders WHERE id=?",(order_id,)).fetchone()
        if order is None:
            raise ValueError("unknown_order")
        if order["symbol"] != symbol:
            raise ValueError("observation_instrument_mismatch")
        if order["status"] != "pending":
            return order["status"]
        if db.execute("SELECT status FROM runs WHERE id=?", (order["account"],)).fetchone()[0] not in {"queued","running"}:
            db.execute("UPDATE sim_orders SET status='cancelled' WHERE id=?", (order_id,))
            return "cancelled"
        obs, recv, created, expiry, opening, closing = map(instant,
            (observed,received,order["created"],order["expiry"],session_open,session_close))
        if recv > expiry + timedelta(minutes=3):
            db.execute("UPDATE sim_orders SET status='expired' WHERE id=?",(order_id,))
            return "expired"
        if (not opening <= obs <= closing or not created <= obs <= expiry or
                not timedelta(0) <= recv-obs <= timedelta(minutes=3) or not positive_integer(mark)
                or not positive_integer(volume)):
            return "pending"
        a = account_state(db,order["account"],symbol)
        last_event = latest_event(db, a["id"])
        if ((a["last_observed"] and obs < instant(a["last_observed"])) or (last_event and obs < last_event)):
            return "pending"
        if not fresh_marks(a,obs,symbol):
            return "pending"
        peak, defensive = valuation(a, a["cash"], a["qty"], mark)
        current = dict(a,defensive=defensive)
        rules = checks(current,order["side"],order["quantity"],mark,volume,session_turnover(db,a["id"],observed),obs)
        db.execute("UPDATE sim_order_terms SET execution_policy=? WHERE order_id=?",(a["policy"],order_id))
        if not all(rules.values()):
            db.execute("UPDATE sim_accounts SET peak=?,defensive=?,version=version+1 WHERE id=?",
                       (peak,int(defensive),a["id"]))
            store_position(db,a,a["qty"],mark,a["basis_paise"],obs.isoformat())
            db.execute("UPDATE sim_orders SET status='rejected',checks=? WHERE id=?",(json.dumps(rules),order_id))
            return "rejected"
        qty = order["quantity"]
        price, fee, change = amounts(order["side"],qty,mark)
        delta = qty if order["side"] == "buy" else -qty
        db.execute("INSERT INTO sim_fills VALUES(?,?,?,?,?,?,?)",(order_id,price,fee,delta,change,obs.isoformat(),a["version"]+1))
        basis = a["basis_paise"] - change if delta > 0 else a["basis_paise"] - a["basis_paise"] * qty // a["qty"]
        peak, defensive = valuation(dict(a,peak=peak,defensive=defensive), a["cash"]+change, a["qty"]+delta, mark)
        db.execute("UPDATE sim_accounts SET cash=cash+?,peak=?,defensive=?,version=version+1 WHERE id=?",
                   (change,peak,int(defensive),a["id"]))
        store_position(db,a,a["qty"]+delta,mark,basis,obs.isoformat())
        db.execute("UPDATE sim_orders SET status='filled',checks=? WHERE id=?",(json.dumps(rules),order_id))
        return "filled"


def apply_event(account, event_id, kind, observed, *, symbol="INFY", **terms):
    """Apply a trusted fixture-operator event. Judge input has no route to this function."""
    when = instant(observed)
    fields = {"mark": {"price", "received"}, "policy": {"version"}, "reset": {"reason"},
              "split": {"numerator", "denominator"}, "dividend": {"paise_per_share"},
              "unsupported_action": {"description"}}
    if (not isinstance(event_id, str) or not 1 <= len(event_id) <= 120 or kind not in fields
            or set(terms) != fields[kind]):
        raise ValueError("invalid_fixture_event")
    if symbol not in SECTORS or (kind in {"policy","reset"} and symbol != "INFY"):
        raise ValueError("invalid_event_instrument")
    payload = json.dumps(terms if symbol == "INFY" else dict(terms,symbol=symbol), sort_keys=True, allow_nan=False)
    with storage.database() as db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT * FROM sim_events WHERE account=? AND event_id=?", (account,event_id)).fetchone()
        if prior:
            if (prior["kind"], prior["observed"], prior["payload"]) != (kind, when.isoformat(), payload):
                raise ValueError("event_conflict")
            return json.loads(prior["outcome"])
        a = account_state(db, account, symbol)
        if a["status"] not in {"queued","running"}:
            raise ValueError("inactive_replay")
        latest = latest_event(db, account)
        if ((latest and when < latest) or
                (a["last_observed"] and when < instant(a["last_observed"]))):
            raise ValueError("stale_event")
        cash, qty, mark = a["cash"], a["qty"], a["mark"]
        peak, defensive = a["peak"], a["defensive"]
        if a["halt_reason"]:
            raise ValueError("unresolved_corporate_action")
        if kind == "policy":
            if terms["version"] not in POSITION_CAP:
                raise ValueError("unknown_policy")
            a["policy"] = terms["version"]
        elif kind == "mark":
            if not positive_integer(terms["price"]) or not timedelta(0) <= instant(terms["received"]) - when <= timedelta(minutes=3):
                raise ValueError("invalid_valuation")
            mark = terms["price"]
            a["last_observed"] = when.isoformat()
            if fresh_marks(a,when,symbol):
                peak, defensive = valuation(a, cash, qty, mark)
        elif kind == "reset":
            if not isinstance(terms["reason"], str) or not terms["reason"].strip():
                raise ValueError("reset_reason_required")
            observed_positions = [instant(p["last_observed"]) for p in a["positions"].values() if p["last_observed"]]
            if (not fresh_marks(a,when) or not observed_positions or
                    when - max(observed_positions) > MARK_WINDOW):
                raise ValueError("fresh_valuation_required")
            if (cash + sum(exposures(a,qty,mark).values())) * 100 <= peak * 92:
                raise ValueError("drawdown_still_breached")
            defensive = False
        else:
            if kind == "split":
                num, den = terms["numerator"], terms["denominator"]
                if not positive_integer(num) or not positive_integer(den):
                    raise ValueError("invalid_split")
                if (qty * num) % den or (mark * den) % num:
                    a["halt_reason"] = "Fractional share or sub-paise mark requires reconciliation."
                else:
                    qty, mark = qty * num // den, mark * den // num
            elif kind == "dividend":
                div = terms["paise_per_share"]
                if not positive_integer(div) or div >= mark:
                    raise ValueError("invalid_dividend")
                # Immediate dividend settlement and ex-dividend mark on the same fixture tick.
                cash += qty * div
                mark -= div
            else:
                if not isinstance(terms["description"], str) or not terms["description"].strip():
                    raise ValueError("missing_action_description")
                a["halt_reason"] = terms["description"][:500]
            db.execute("UPDATE sim_orders SET status='cancelled' WHERE account=? AND status='pending'", (account,))
            # A theoretical action adjustment does not constitute a fresh market valuation.
            a["last_observed"] = None
        version = a["version"] + 1
        db.execute("UPDATE sim_accounts SET cash=?,peak=?,defensive=?,version=? WHERE id=?",
                   (cash,peak,int(defensive),version,account))
        basis = a["basis_paise"]
        store_position(db,a,qty,mark,basis,a["last_observed"])
        outcome = dict(version=version, cash_paise=cash, quantity=qty, mark_paise=mark, basis_paise=basis, symbol=symbol,
                       peak_paise=peak, defensive=bool(defensive), policy=a["policy"], halt_reason=a["halt_reason"])
        db.execute("INSERT INTO sim_events VALUES(?,?,?,?,?,?,?,?)",
                   (account,event_id,kind,when.isoformat(),storage.now(),payload,json.dumps(outcome),version))
        return outcome


def demo(run):
    account = run["id"]
    with storage.database() as db:
        db.execute("INSERT INTO sim_accounts SELECT id,?,0,0,?,0,0 FROM runs "
                   "WHERE id=? AND mode='fixture' AND parent_id IS NULL AND status IN ('queued','running') "
                   "ON CONFLICT(id) DO NOTHING", (DEPOSIT,DEPOSIT,account))
        active = db.execute("SELECT 1 FROM runs WHERE id=? AND status IN ('queued','running')", (account,)).fetchone()
        if not active:
            return
    if run["result"]["risk"]["action"] != "PROPOSE":
        return
    forecast = run["result"]["forecast"]
    symbol = forecast["reference"]["company"]
    from decimal import Decimal
    mark = int(Decimal(str(forecast["reference"]["stock_close"])) * 100)
    # Independent synthetic next session and market observations from the fixture calendar.
    day = forecast["reference"]["sessions"][0]
    def instant(time):
        return day + "T" + time + "+05:30"
    qty = DEPOSIT * 8 // (100 * mark)
    if qty < 1:
        return
    order = propose(account,forecast["revision_id"],"buy",qty,mark,100000,
                    instant("10:00:00"),instant("15:30:00"),symbol=symbol)
    fill(order,mark+10,100000,instant("10:01:00"),instant("10:02:00"),instant("09:15:00"),instant("15:30:00"),symbol=symbol)
    if run.get("fixture_basket"):
        # Synthetic policy exercise. Additional holdings carry no research recommendation.
        for symbol, size in (("FIX-IT-B", 80), ("FIX-IT-C", 95), ("FIX-BANK", 50)):
            basket_order = propose(account,"basket-" + symbol,"buy",size,100_000,100_000,
                                   instant("10:02:00"),instant("15:30:00"),symbol=symbol)
            fill(basket_order,100_000,100_000,instant("10:02:00"),instant("10:02:00"),
                 instant("09:15:00"),instant("15:30:00"),symbol=symbol)
    if run.get("fixture_corporate_actions"):
        apply_event(account,"fixture-2-for-1","split",instant("10:03:00"),numerator=2,denominator=1)
        apply_event(account,"fixture-dividend","dividend",instant("10:04:00"),paise_per_share=100)


def snapshot(workspace, run_id):
    run = storage.get(workspace, run_id)
    if run["mode"] != "fixture":
        return dict(mode=run["mode"],cash_inr=None,positions=[],orders=[],status="Proposal only")
    with storage.database() as db:
        db.execute("BEGIN")
        if not db.execute("SELECT 1 FROM sim_accounts WHERE id=?",(run_id,)).fetchone():
            return dict(mode="fixture",cash_inr=None,positions=[],orders=[],status="Unavailable")
        a = account_state(db,run_id)
        orders = [dict(r,checks=json.loads(r["checks"]),
                       approval_checks=json.loads(r["approval_checks"]) if r["approval_checks"] else None) for r in db.execute(
            "SELECT o.*,t.approval_policy,t.execution_policy,t.approval_checks FROM sim_orders o LEFT JOIN sim_order_terms t "
            "ON t.order_id=o.id WHERE o.account=? ORDER BY o.created,o.id", (run_id,))]
        ledger = [dict(r) for r in db.execute("SELECT f.*,o.symbol FROM sim_fills f JOIN sim_orders o ON o.id=f.order_id "
                                             "WHERE o.account=? ORDER BY f.version",(run_id,))]
        events = [dict(r,payload=json.loads(r["payload"]),outcome=json.loads(r["outcome"])) for r in db.execute(
            "SELECT * FROM sim_events WHERE account=? ORDER BY version", (run_id,))]
    values = exposures(a,a["qty"],a["mark"])
    nav = a["cash"] + sum(values.values())
    return dict(mode="fixture",policy=a["policy"],cash_inr=a["cash"]/100,version=a["version"],
                nav_inr=nav/100 if not a["halt_reason"] else None, peak_inr=a["peak"]/100,
                drawdown=1-nav/a["peak"] if not a["halt_reason"] else None, defensive=bool(a["defensive"]),
                halt_reason=a["halt_reason"], events=events,
                sector_value_inr={sector:value/100 for sector,value in sector_values(values).items() if value},
                positions=[dict(symbol=symbol,sector=SECTORS[symbol],quantity=pos["qty"],price_inr=pos["mark"]/100,
                                cost_basis_inr=pos["basis_paise"]/100,
                                average_cost_inr=pos["basis_paise"]/(100*pos["qty"]),observed_at=pos["last_observed"])
                           for symbol,pos in sorted(a["positions"].items()) if pos["qty"]],
                orders=orders,ledger=ledger,status="Halted data" if a["halt_reason"] else "Defensive" if a["defensive"] else "Normal",
                stress_loss_inr=stress_inr(values) if not a["halt_reason"] else {})


if __name__ == "__main__":
    import argparse
    from . import config, workflow

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basket", action="store_true", help="Replay synthetic multi-instrument orders and joint stresses")
    args = parser.parse_args()
    config.load()
    storage.migrate()
    workspace = storage.session(None)
    run = storage.create(workspace, "fixture")
    run["fixture_corporate_actions"] = True
    run["fixture_basket"] = args.basket
    workflow.execute(workspace, run)
    result = snapshot(workspace, run["id"])
    print(json.dumps({"mode":"fixture", "run_id":run["id"], "portfolio":result}, indent=2))
