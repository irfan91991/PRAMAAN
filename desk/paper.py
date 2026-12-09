"""Single-instrument, isolated replay account. All cash and prices use integer paise."""
from datetime import datetime, timedelta
from hashlib import sha256
import json

from . import storage

DEPOSIT = 100_000_000
POLICY = "paper-infy-v1"
STRESSES = {"Broad decline": 15, "Technology decline": 25, "Company gap": 40,
            "Demand slowdown": 20, "Illiquidity haircut": 30}


def amounts(side, qty, mark):
    # Ten basis points adverse slippage, plus five basis points transaction cost.
    slip = (mark + 999) // 1000
    price = mark + slip if side == "buy" else mark - slip
    fee = (price * qty * 5 + 9999) // 10000
    return price, fee, (-price * qty if side == "buy" else price * qty) - fee


def checks(account, side, qty, mark, volume, turnover):
    price, fee, change = amounts(side, qty, mark)
    after_qty = account["qty"] + (qty if side == "buy" else -qty)
    after_cash = account["cash"] + change
    invested = after_qty * mark
    nav = invested + after_cash
    reducing = side == "sell" and 0 <= after_qty < account["qty"]
    return {"whole_shares": type(qty) is int and qty > 0, "ownership": after_qty >= 0,
            "cash": after_cash >= 0, "cash_floor": reducing or after_cash * 10 >= nav,
            "position_cap": reducing or invested * 10 <= nav, "sector_cap": reducing or invested * 4 <= nav,
            "stress_budget": reducing or all(invested * haircut <= nav * 6 for haircut in STRESSES.values()),
            "defensive": reducing or not account["defensive"], "liquidity": qty * 100 <= volume,
            "turnover": reducing or (turnover + qty * price) * 4 <= nav}


def propose(account, proposal, side, qty, mark, volume, created, expiry):
    if side not in {"buy","sell"} or type(qty) is not int or qty <= 0 or mark <= 0 or volume < 0:
        raise ValueError("invalid_order")
    order_id = sha256(f"{account}|{proposal}".encode()).hexdigest()[:24]
    with storage.database() as db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT * FROM sim_orders WHERE id=?", (order_id,)).fetchone()
        if prior:
            if (side,qty,created,expiry) != (prior["side"],prior["quantity"],prior["created"],prior["expiry"]):
                raise ValueError("proposal_conflict")
            return order_id
        a = db.execute("SELECT * FROM sim_accounts WHERE id=?", (account,)).fetchone()
        active = db.execute("SELECT status FROM runs WHERE id=?", (account,)).fetchone()[0]
        if active not in {"queued","running"}:
            raise ValueError("inactive_replay")
        pending = db.execute("SELECT 1 FROM sim_orders WHERE account=? AND status='pending'",(account,)).fetchone()
        rules = checks(a,side,qty,mark,volume,session_turnover(db,account,created))
        rules["pending_commitments_clear"] = pending is None
        status = "pending" if all(rules.values()) else "rejected"
        db.execute("INSERT INTO sim_orders VALUES(?,?,?,?,?,?,?,?,?)",(order_id,account,proposal,side,qty,created,expiry,status,json.dumps(rules)))
    return order_id


def session_turnover(db,account,instant):
    return db.execute("SELECT COALESCE(SUM(ABS(f.quantity_delta)*f.price),0) FROM sim_fills f JOIN sim_orders o ON o.id=f.order_id WHERE o.account=? AND substr(f.observed,1,10)=?", (account,instant[:10])).fetchone()[0]


def fill(order_id, mark, volume, observed, received, session_open, session_close):
    with storage.database() as db:
        db.execute("BEGIN IMMEDIATE")
        order = db.execute("SELECT * FROM sim_orders WHERE id=?",(order_id,)).fetchone()
        if order["status"] != "pending":
            return order["status"]
        if db.execute("SELECT status FROM runs WHERE id=?", (order["account"],)).fetchone()[0] not in {"queued","running"}:
            db.execute("UPDATE sim_orders SET status='cancelled' WHERE id=?", (order_id,))
            return "cancelled"
        obs, recv, created, expiry, opening, closing = map(datetime.fromisoformat,
            (observed,received,order["created"],order["expiry"],session_open,session_close))
        if recv > expiry + timedelta(minutes=3):
            db.execute("UPDATE sim_orders SET status='expired' WHERE id=?",(order_id,))
            return "expired"
        if (not opening <= obs <= closing or not created <= obs <= expiry or
                not timedelta(0) <= recv-obs <= timedelta(minutes=3) or mark <= 0 or volume <= 0):
            return "pending"
        a = db.execute("SELECT * FROM sim_accounts WHERE id=?",(order["account"],)).fetchone()
        nav = a["cash"] + a["qty"] * mark
        peak = max(nav,a["peak"])
        defensive = a["defensive"] or nav * 100 <= peak * 92
        current = dict(a,defensive=defensive)
        rules = checks(current,order["side"],order["quantity"],mark,volume,session_turnover(db,a["id"],observed))
        db.execute("UPDATE sim_accounts SET mark=?,peak=?,defensive=?,version=version+1 WHERE id=?",(mark,peak,int(defensive),a["id"]))
        if not all(rules.values()):
            db.execute("UPDATE sim_orders SET status='rejected',checks=? WHERE id=?",(json.dumps(rules),order_id))
            return "rejected"
        qty = order["quantity"]
        price, fee, change = amounts(order["side"],qty,mark)
        delta = qty if order["side"] == "buy" else -qty
        db.execute("INSERT INTO sim_fills VALUES(?,?,?,?,?,?,?)",(order_id,price,fee,delta,change,observed,a["version"]+1))
        db.execute("UPDATE sim_accounts SET cash=cash+?,qty=qty+? WHERE id=?",(change,delta,a["id"]))
        db.execute("UPDATE sim_orders SET status='filled',checks=? WHERE id=?",(json.dumps(rules),order_id))
        return "filled"


def demo(run):
    account = run["id"]
    with storage.database() as db:
        db.execute("INSERT OR IGNORE INTO sim_accounts VALUES(?,?,0,0,?,0,0)",(account,DEPOSIT,DEPOSIT))
    if run["result"]["risk"]["action"] != "PROPOSE":
        return
    forecast = run["result"]["forecast"]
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
                    instant("10:00:00"),instant("15:30:00"))
    fill(order,mark+10,100000,instant("10:01:00"),instant("10:02:00"),instant("09:15:00"),instant("15:30:00"))


def snapshot(workspace, run_id):
    run = storage.get(workspace, run_id)
    if run["mode"] != "fixture":
        return dict(mode=run["mode"],cash_inr=None,positions=[],orders=[],status="Proposal only")
    with storage.database() as db:
        a = db.execute("SELECT * FROM sim_accounts WHERE id=?",(run_id,)).fetchone()
        if not a:
            return dict(mode="fixture",cash_inr=None,positions=[],orders=[],status="Unavailable")
        orders = [dict(r,symbol="INFY",checks=json.loads(r["checks"])) for r in db.execute("SELECT * FROM sim_orders WHERE account=?",(run_id,))]
        ledger = [dict(r) for r in db.execute("SELECT f.* FROM sim_fills f JOIN sim_orders o ON o.id=f.order_id WHERE o.account=?",(run_id,))]
    return dict(mode="fixture",policy=POLICY,cash_inr=a["cash"]/100,version=a["version"],
                positions=[dict(symbol="INFY",quantity=a["qty"],price_inr=a["mark"]/100)] if a["qty"] else [],
                orders=orders,ledger=ledger,status="Defensive" if a["defensive"] else "Normal",
                stress_loss_inr={name:a["qty"]*a["mark"]*pct/10000 for name,pct in STRESSES.items()})
