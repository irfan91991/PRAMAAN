"""Single-instrument live paper account. Only the operator supplies observed bars and rights."""
from datetime import timedelta
from math import gcd
import json
import os

from research.forecast import identifier
from sources import market
from . import paper, storage


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _grant(policy, now):
    market._policy(policy, now)
    _check({"XNSE:INFY:EQ:1M", "XNSE:INFY:CORPORATE_ACTIONS"} <= set(policy["products"])
           and "paper_execution" in policy["uses"], "Missing execution or corporate-action rights")


def _bar(policy, value, now):
    _grant(policy, now)
    market._source(value, policy["source_host"])
    _check((value["schema"], value["provider"], value["agreement_ref"], value["product"], value["isin"],
            value["price_unit"], value["volume_unit"], value["trading_status"]) ==
           ("live-paper-bar-v1", policy["provider"], policy["agreement_ref"], "XNSE:INFY:EQ",
            "INE009A01021", "INR paise", "shares per minute", "trading"), "Ineligible execution source or units")
    _check(paper.positive_integer(value["close_paise"]) and paper.positive_integer(value["volume"]),
           "Invalid price or minute volume")
    start, end, available, opening, close, coverage_start, coverage_end = (
        paper.instant(value[key]) for key in ("bar_start", "bar_end", "available_at", "session_open",
                                              "session_close", "actions_from", "actions_through"))
    _check(opening.date() == close.date() and opening <= start < end <= close and
           start.second == start.microsecond == 0 and end-start == timedelta(minutes=1) and
           end <= available <= now <= end + paper.MARK_WINDOW, "Stale, future or out-of-session bar")
    _check(coverage_start <= start and end <= coverage_end <= now and isinstance(value["actions"], list),
           "Incomplete action coverage")
    return start, end, close, coverage_start


def _recheck_delivery(policy_path, policy_hash, bar):
    """Validate the same active grant and bar again before persisting changes."""
    current, current_hash = market._read_file(policy_path)
    committed = paper.instant(storage.now())
    _bar(current, bar, committed)
    _check(current_hash == policy_hash, "Execution authority changed during processing")
    return committed


def _observe(db, workspace, end, bar):
    terms = (bar["close_paise"], bar["volume"], paper.instant(bar["session_open"]).isoformat(),
             paper.instant(bar["session_close"]).isoformat())
    previous = db.execute("SELECT price,volume,opening,closing FROM live_bar_history "
                          "WHERE workspace=? AND observed=?", (workspace,end.isoformat())).fetchone()
    if previous is None:
        db.execute("INSERT INTO live_bar_history VALUES(?,?,?,?,?,?)", (workspace,end.isoformat(),*terms))
    else:
        _check(tuple(previous[i] for i in range(4)) == terms, "Corrected minute bar requires review")


def _actions(db, workspace, book, bar, start, end):
    """Apply eligible entitlements atomically. Unresolved corrections halt valuation."""
    _check(len(bar["actions"]) <= 100, "Corporate-action delivery is too large")
    qty, basis, cash = book["quantity"], book["basis"], book["cash_paise"]
    previous = paper.instant(book["observed"]) if book["observed"] else None
    changed = False
    last = None
    for event in bar["actions"]:
        key = market._text(event["id"])
        effective, published = (paper.instant(event[k]) for k in ("effective_at","published_at"))
        _check(start <= effective <= end and published <= end and (last is None or last < (effective,key)),
               "Unordered or out-of-coverage corporate action")
        last = effective,key
        payload = json.dumps(event,sort_keys=True,separators=(",",":"),allow_nan=False)
        prior = db.execute("SELECT payload FROM live_action_history WHERE workspace=? AND event_id=?",
                           (workspace,key)).fetchone()
        if prior and prior[0] == payload:
            continue
        changed = True
        reason = None
        if prior:
            reason = "Corporate-action correction requires reconciliation"
        elif previous and effective <= previous and qty:
            reason = "Previously unreported corporate action requires reconciliation"
        elif qty and event["kind"] in {"split","bonus"}:
            # Both kinds declare the total post-action shares per pre-action share.
            n, d = event["numerator"], event["denominator"]
            if not paper.positive_integer(n) or not paper.positive_integer(d) or gcd(n,d) != 1 or qty*n % d:
                reason = "Unsupported fractional corporate-action entitlement"
            elif qty*n//d > 1_000_000_000:
                reason = "Share entitlement exceeds the account limit"
            else:
                qty = qty*n//d
        elif qty and event["kind"] == "dividend":
            per_share = event["paise_per_share"]
            if not paper.positive_integer(per_share) or cash + qty*per_share > 10**16:
                reason = "Dividend entitlement exceeds the account limit"
            else:
                cash += qty*per_share
        elif qty:
            reason = "Unsupported corporate action requires reconciliation"
        if not prior:
            db.execute("INSERT INTO live_action_history VALUES(?,?,?,?,?)",
                       (workspace,key,effective.isoformat(),payload,reason or "applied"))
        if reason:
            db.execute("INSERT INTO live_action_exceptions VALUES(?,?,?,?,?)",
                       (workspace,key,payload,storage.now(),reason))
            db.execute("UPDATE live_books SET halt_reason=? WHERE workspace=?", (reason,workspace))
            return True, reason
        db.execute("UPDATE live_books SET quantity=?,basis=? WHERE workspace=?", (qty,basis,workspace))
        db.execute("UPDATE accounts SET cash_paise=?,version=version+1 WHERE workspace=?", (cash,workspace))
    return changed,None


def _mark_after_actions(db, workspace, price, end):
    book = db.execute("SELECT b.quantity,b.defensive,a.cash_paise,a.peak_paise FROM live_books b JOIN accounts a "
                      "ON a.workspace=b.workspace WHERE b.workspace=?", (workspace,)).fetchone()
    nav = book["cash_paise"] + book["quantity"] * price
    peak = max(book["peak_paise"],nav)
    defensive = bool(book["defensive"] or nav*100 <= peak*92)
    db.execute("UPDATE live_books SET mark=?,observed=?,defensive=? WHERE workspace=?",
               (price,end.isoformat(),int(defensive),workspace))
    db.execute("UPDATE accounts SET peak_paise=?,version=version+1 WHERE workspace=?", (peak,workspace))


def _policy():
    version = os.getenv("PRAMAAN_PAPER_POLICY", paper.POLICY)
    _check(version in paper.POSITION_CAP, "Unknown active paper policy")
    return version


def _order(db, order_id):
    row = db.execute("SELECT * FROM live_orders WHERE id=?", (order_id,)).fetchone()
    return dict(row, checks=json.loads(row["checks"]))


def process(run_id):
    """Advance the canonical research decision once using the current operator delivery."""
    with storage.database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        _check(row and row["mode"] == "live" and row["parent_id"] is None and row["status"] == "succeeded"
               and row["symbol"] == "INFY", "A successful root live INFY run is required")
        workspace = row["workspace"]
        run = json.loads(row["payload"])
        result = run["result"]
        forecast = result["forecast"]
        ref = forecast.get("reference", {})
        _check(forecast.get("performance_eligible") is True and forecast.get("mode") == "live" and
               forecast.get("status") == "pending" and ref.get("company") == "INFY" and
               ref.get("benchmark") == "NIFTY 50", "A published live INFY forecast is required")
        revision = forecast["revision_id"]
        publication = db.execute(
            "SELECT run_id FROM forecast_revisions WHERE workspace=? AND event_id=? AND revision_id=?",
            (workspace, forecast.get("event_id"), revision),
        ).fetchone()
        _check(publication is not None, "The forecast has no prospective publication record")
        order_id = identifier("live-order-v1", workspace, revision)
        old = db.execute("SELECT * FROM live_orders WHERE id=?", (order_id,)).fetchone()
        intention = identifier(revision, result["risk"], forecast.get("outcomes"), ref)
        canonical_run = publication["run_id"]
        if canonical_run != run_id:
            origin = db.execute("SELECT payload FROM runs WHERE id=?", (canonical_run,)).fetchone()
            baseline = json.loads(origin[0])["result"]
            expected = identifier(revision, baseline["risk"], baseline["forecast"].get("outcomes"),
                                  baseline["forecast"]["reference"])
            _check(expected == intention, "Canonical proposal payload conflict")
        if old and old["status"] != "pending":
            return _order(db, order_id)
        now = paper.instant(storage.now())
        latest = db.execute("SELECT payload,status FROM runs WHERE workspace=? AND parent_id IS NULL AND mode='live' AND symbol='INFY' "
                            "AND status IN ('succeeded','degraded') AND created_at>? ORDER BY created_at DESC,id DESC LIMIT 1",
                            (workspace,row["created_at"])).fetchone()
        newer = False
        if latest:
            latest_result = json.loads(latest["payload"])["result"]
            latest_forecast = latest_result.get("forecast", {})
            newest = identifier(latest_forecast.get("revision_id"),latest_result.get("risk"),
                                latest_forecast.get("outcomes"),latest_forecast.get("reference"))
            newer = latest["status"] != "succeeded" or newest != intention
        if old and (newer or now > paper.instant(old["expiry"]) + paper.MARK_WINDOW):
            db.execute("UPDATE live_orders SET status=? WHERE id=?", ("superseded" if newer else "expired", order_id))
            return _order(db, order_id)
        _check(not newer, "A newer root live research decision exists")
        version = _policy()
        action = result["risk"]["action"]
        _check(action in {"NO_ACTION","PROPOSE"}, "Unrecognized research action")
        if not old:
            db.execute("UPDATE live_orders SET status='superseded' WHERE workspace=? AND status='pending'", (workspace,))
        if action == "NO_ACTION" and not db.execute("SELECT 1 FROM live_books WHERE workspace=? AND quantity>0",
                                                     (workspace,)).fetchone():
            db.execute("INSERT INTO live_orders(id,workspace,run_id,revision,side,quantity,status,created,"
                       "approval_policy,checks) VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (order_id,workspace,canonical_run,revision,"none",0,"no_action",storage.now(),version,
                        json.dumps({"research":result["risk"]["reason"]})))
            return _order(db, order_id)
        policy_path = os.environ.get("PRAMAAN_MARKET_POLICY_FILE")
        bar_path = os.environ.get("PRAMAAN_EXECUTION_FILE")
        _check(policy_path and bar_path, "Configure an operator policy and execution delivery")
        policy, policy_hash = market._read_file(policy_path)
        bar, bar_hash = market._read_file(bar_path)
        start, end, close, coverage_start = _bar(policy, bar, now)
        _check(ref["sessions"][0] == end.date().isoformat(), "A fresh event reference is required for this session")
        if ref.get("next_session_close_at"):
            _check(close == paper.instant(ref["next_session_close_at"]),
                   "Execution close disagrees with the published reference calendar")
        source = next((item for item in run["items"] if item.get("kind") == "price" and
                       item.get("symbol") == "INFY" and item.get("fixture") is False), {})
        _check(all(source.get(key) == policy[key] for key in ("provider","agreement_ref","source_host")),
               "Execution grant must match the research source")
        db.execute("INSERT INTO live_books(workspace) VALUES(?) ON CONFLICT(workspace) DO NOTHING", (workspace,))
        book = db.execute("SELECT b.*,a.cash_paise,a.version,a.peak_paise FROM live_books b JOIN accounts a "
                          "ON a.workspace=b.workspace WHERE b.workspace=?", (workspace,)).fetchone()
        if book["quantity"] or old:
            _check(all(book[k] == policy[k] for k in ("provider","source_host","agreement_ref")),
                   "Execution grant differs from the account source")
        db.execute("UPDATE live_books SET provider=?,source_host=?,agreement_ref=? WHERE workspace=?",
                   (policy["provider"],policy["source_host"],policy["agreement_ref"],workspace))
        if old:
            _check(coverage_start <= paper.instant(old["created"]), "Incomplete corporate-action history for order")
            _check(close == paper.instant(old["expiry"]), "Session expiry changed")
        _observe(db, workspace, end, bar)
        if old and start < paper.instant(old["created"]):
            _recheck_delivery(policy_path, policy_hash, bar)
            return _order(db, order_id)
        if book["observed"]:
            _check(end >= paper.instant(book["observed"]), "Execution observation predates account valuation")
        if book["quantity"]:
            _check(coverage_start <= paper.instant(book["observed"]), "Incomplete corporate-action history for holdings")
        _check(not book["halt_reason"], "Paper account paused for corporate-action reconciliation")
        changed, reason = _actions(db,workspace,book,bar,coverage_start,end)
        if changed:
            _recheck_delivery(policy_path, policy_hash, bar)
            if not reason:
                _mark_after_actions(db,workspace,bar["close_paise"],end)
            if old:
                db.execute("UPDATE live_orders SET status=?,execution_evidence=? WHERE id=?",
                           ("halted" if reason else "cancelled",json.dumps(bar),order_id))
                return _order(db, order_id)
            if reason:
                return {"status":"halted","reason":reason}
            book = db.execute("SELECT b.*,a.cash_paise,a.version,a.peak_paise FROM live_books b JOIN accounts a "
                              "ON a.workspace=b.workspace WHERE b.workspace=?", (workspace,)).fetchone()
        price, volume, holding = bar["close_paise"], bar["volume"], book["quantity"]
        nav = book["cash_paise"] + holding * price
        peak = max(nav, book["peak_paise"])
        defensive = book["defensive"] or nav * 100 <= peak * 92
        state = dict(qty=holding, cash=book["cash_paise"], symbol="INFY", positions={}, peak=peak,
                     policy=version, defensive=defensive)
        target = 0 if defensive else nav * min(8, paper.POSITION_CAP[version]) // (100 * price)
        if action == "NO_ACTION" and not defensive:
            # Reduce a drift breach; otherwise retain the existing holding.
            target = min(holding, nav * paper.POSITION_CAP[version] // (100 * price))
        side = old["side"] if old else "buy" if target > holding else "sell"
        qty = old["quantity"] if old else min(abs(target-holding), volume // 100)
        turnover = db.execute("SELECT COALESCE(SUM(ABS(f.quantity_delta)*f.price),0) FROM live_fills f "
                              "JOIN live_orders o ON o.id=f.order_id WHERE o.workspace=? AND f.session_date=?",
                              (workspace,end.date().isoformat())).fetchone()[0]
        checks = paper.checks(state,side,qty,price,volume,turnover,end)
        proposed_holding = holding + (qty if side == "buy" else -qty)
        audit = dict(account_version=book["version"], cash_paise=book["cash_paise"], held_shares=holding,
                     mark_paise=price, peak_paise=peak, defensive=bool(defensive), turnover_paise=int(turnover),
                     stress_before_inr=paper.stress_inr({"INFY": holding * price}),
                     stress_after_inr=(paper.stress_inr({"INFY": proposed_holding * price})
                                       if proposed_holding >= 0 else None))
        evidence = json.dumps(dict(bar=bar, bar_sha256=bar_hash, policy_sha256=policy_hash, risk_inputs=audit))
        db.execute("UPDATE live_books SET mark=?,observed=?,defensive=? WHERE workspace=?",
                   (price,end.isoformat(),int(defensive),workspace))
        mark_changed = (book["observed"] != end.isoformat() or book["mark"] != price or
                        bool(book["defensive"]) != bool(defensive) or book["peak_paise"] != peak)
        status = "pending" if all(checks.values()) else "rejected"
        committed = _recheck_delivery(policy_path, policy_hash, bar)
        _check(version == _policy(), "Active paper policy changed during processing")
        if mark_changed:
            db.execute("UPDATE accounts SET peak_paise=?,version=version+1 WHERE workspace=?", (peak, workspace))
        if not old:
            if qty == 0:
                status, side = "no_action", "none"
            _check(committed < close, "No remaining session for a new order")
            db.execute("INSERT INTO live_orders(id,workspace,run_id,revision,side,quantity,status,created,expiry,"
                       "approval_policy,checks,approval_checks,approval_evidence) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (order_id,workspace,canonical_run,revision,side,qty,status,committed.isoformat(),close.isoformat(),
                        version,json.dumps(checks),json.dumps(checks),evidence))
        else:
            # A completed one-minute bar must start after submission. The same minute
            # cannot authorize a second fill for another workspace order.
            used = db.execute("SELECT 1 FROM live_fills f JOIN live_orders o ON o.id=f.order_id WHERE "
                              "o.workspace=? AND f.observed=?", (workspace,end.isoformat())).fetchone()
            if used:
                return _order(db, order_id)
            if all(checks.values()):
                fill_price, fee, delta = paper.amounts(side,qty,price)
                quantity_delta = qty if side == "buy" else -qty
                basis = book["basis"] - delta if side == "buy" else book["basis"] - book["basis"] * qty // holding
                cash = book["cash_paise"] + delta
                nav_after = cash + (holding + quantity_delta) * price
                db.execute("UPDATE accounts SET cash_paise=?,version=version+1 WHERE workspace=?", (cash,workspace))
                db.execute("UPDATE live_books SET quantity=?,basis=?,defensive=? WHERE workspace=?",
                           (holding+quantity_delta,basis,int(defensive or nav_after*100 <= peak*92),workspace))
                db.execute("INSERT INTO live_fills VALUES(?,?,?,?,?,?,?,?)",
                           (order_id,end.isoformat(),end.date().isoformat(),quantity_delta,fill_price,fee,delta,
                            book["version"] + int(mark_changed) + 1))
                status = "filled"
            db.execute("UPDATE live_orders SET status=?,checks=?,execution_policy=?,execution_evidence=? WHERE id=?",
                       (status,json.dumps(checks),version,evidence,order_id))
        return _order(db, order_id)


def _mark_account(workspace, reset_reason=None):
    with storage.database() as db:
        db.execute("BEGIN IMMEDIATE")
        state = db.execute("SELECT b.*,a.cash_paise,a.peak_paise FROM accounts a JOIN live_books b ON "
                           "a.workspace=b.workspace WHERE a.workspace=?", (workspace,)).fetchone()
        _check(state and not state["halt_reason"], "An active live paper account is required")
        if reset_reason:
            _check(state["defensive"], "Account is not in defensive mode")
        policy_path, bar_path = os.getenv("PRAMAAN_MARKET_POLICY_FILE"), os.getenv("PRAMAAN_EXECUTION_FILE")
        _check(policy_path and bar_path, "Configure an operator policy and execution delivery")
        policy, policy_hash = market._read_file(policy_path)
        bar, _ = market._read_file(bar_path)
        now = paper.instant(storage.now())
        _,end,_,coverage_start = _bar(policy,bar,now)
        _check(all(state[k] == policy[k] for k in ("provider","source_host","agreement_ref")),
               "Execution grant differs from the account source")
        prev = paper.instant(state["observed"])
        _check(coverage_start <= prev <= end, "Action or valuation reconciliation required")
        _observe(db,workspace,end,bar)
        changed, reason = _actions(db,workspace,state,bar,coverage_start,end)
        committed = _recheck_delivery(policy_path, policy_hash, bar)
        if changed:
            db.execute("UPDATE live_orders SET status=?,execution_evidence=? WHERE workspace=? AND status='pending'",
                       ("halted" if reason else "cancelled",json.dumps(bar),workspace))
        if reason:
            return {"status":"halted","reason":reason}
        book = db.execute("SELECT b.quantity,a.cash_paise FROM accounts a JOIN live_books b "
                          "ON a.workspace=b.workspace WHERE a.workspace=?", (workspace,)).fetchone()
        nav = book["cash_paise"] + book["quantity"]*bar["close_paise"]
        peak = max(state["peak_paise"],nav)
        defensive = bool(state["defensive"] or nav*100 <= peak*92)
        if reset_reason:
            _check(nav*100 > peak*92, "Drawdown remains above the defensive trigger")
            db.execute("INSERT INTO live_resets VALUES(?,?,?,?,?)",
                       (workspace,end.isoformat(),committed.isoformat(),reset_reason,_policy()))
            defensive = False
        if changed or end != prev or bool(state["defensive"]) != defensive or peak != state["peak_paise"] or reset_reason:
            db.execute("UPDATE live_books SET defensive=?,mark=?,observed=? WHERE workspace=?",
                       (int(defensive),bar["close_paise"],end.isoformat(),workspace))
            db.execute("UPDATE accounts SET version=version+1,peak_paise=? WHERE workspace=?", (peak,workspace))
    return {"status":"reset" if reset_reason else "defensive" if defensive else "marked","observed":end.isoformat()}


def mark(workspace):
    """Refresh a held account without requiring another research decision."""
    return _mark_account(workspace)


def reset_defensive(workspace, reason):
    """Operator-only recovery with a fresh authorized valuation and unchanged peak."""
    return _mark_account(workspace, market._text(reason))


def snapshot(workspace):
    with storage.database() as db:
        if hasattr(db, "raw"):
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        else:
            db.execute("BEGIN")
        a = db.execute("SELECT a.*,b.quantity,b.mark,b.basis,b.observed,b.defensive,b.halt_reason FROM accounts a "
                       "LEFT JOIN live_books b ON a.workspace=b.workspace WHERE a.workspace=?", (workspace,)).fetchone()
        orders = []
        for row in db.execute(
            "SELECT id,side,quantity,status,created,expiry,approval_policy,execution_policy,checks,approval_checks,"
            "approval_evidence,execution_evidence FROM live_orders WHERE workspace=? ORDER BY created,id", (workspace,)
        ):
            order = dict(row, symbol="INFY", checks=json.loads(row["checks"]),
                         approval_checks=json.loads(row["approval_checks"] or row["checks"]))
            for stage in ("approval", "execution"):
                evidence = json.loads(order.pop(stage + "_evidence") or "{}")
                if evidence.get("risk_inputs"):
                    order[stage + "_risk_inputs"] = evidence["risk_inputs"]
            orders.append(order)
        events = [dict(r) for r in db.execute("SELECT event_id,effective,result FROM live_action_history WHERE workspace=? "
                                              "ORDER BY effective,event_id",(workspace,))]
        exceptions = [dict(r) for r in db.execute("SELECT event_id,recorded_at,reason FROM live_action_exceptions "
                                                   "WHERE workspace=? ORDER BY recorded_at",(workspace,))]
        ledger = [dict(r,symbol="INFY") for r in db.execute("SELECT f.* FROM live_fills f JOIN live_orders o ON "
                  "f.order_id=o.id WHERE o.workspace=? ORDER BY version", (workspace,))]
    qty = a["quantity"] or 0
    valid = not qty or (not a["halt_reason"] and timedelta(0) <= paper.instant(storage.now()) - paper.instant(a["observed"]) <= paper.MARK_WINDOW)
    nav = a["cash_paise"] + qty*(a["mark"] or 0)
    return dict(mode="live",cash_inr=a["cash_paise"]/100,version=a["version"],nav_inr=nav/100 if valid else None,
                peak_inr=a["peak_paise"]/100,drawdown=1-nav/a["peak_paise"] if valid else None,
                defensive=bool(a["defensive"]),halt_reason=a["halt_reason"] or (None if valid else "Stale holding mark"),
                status=a["halt_reason"] or ("Stale holding mark" if not valid else "Defensive" if a["defensive"]
                       else "Normal" if orders else "Awaiting eligible live evidence"),
                positions=[dict(symbol="INFY",sector="Technology",quantity=qty,price_inr=a["mark"]/100,
                                observed_at=a["observed"],cost_basis_inr=a["basis"]/100)] if qty else [],
                stress_loss_inr=paper.stress_inr({"INFY":qty*(a["mark"] or 0)}) if valid else {},
                sector_value_inr={"Technology":qty*a["mark"]/100} if qty and valid else {},
                orders=orders,ledger=ledger,events=events+exceptions)
