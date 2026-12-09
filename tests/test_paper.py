import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from desk import paper, storage


def tick(minute):
    return f"2026-12-10T10:{minute:02d}:00+05:30"


class PaperLifecycleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"DESK_DB": tmp.name + "/desk.sqlite"})
        env.start()
        self.addCleanup(env.stop)
        storage.migrate()
        self.workspace = storage.session(None)
        self.account = storage.create(self.workspace, "fixture")["id"]
        with storage.database() as db:
            db.execute("INSERT INTO sim_accounts VALUES(?,?,0,0,?,0,0)",
                       (self.account, paper.DEPOSIT, paper.DEPOSIT))

    def order(self, key, side="buy", qty=80, mark=100_000, minute=0):
        return paper.propose(self.account, key, side, qty, mark, 100_000, tick(minute), tick(59))

    def fill(self, order, minute=1, price=100_000):
        return paper.fill(order, price, 100_000, tick(minute), tick(minute), tick(0), tick(59))

    def event(self, event_id, kind, minute, **terms):
        return paper.apply_event(self.account, event_id, kind, tick(minute), **terms)

    def snapshot(self):
        return paper.snapshot(self.workspace, self.account)

    def test_policy_tightening_and_proposal_payload_conflict(self):
        order = self.order("q1")
        self.assertEqual(self.order("q1"), order)
        with self.assertRaisesRegex(ValueError, "proposal_conflict"):
            self.order("q1", mark=99_999)
        self.event("policy-1", "policy", 2, version="paper-infy-cautious-v1")
        self.assertEqual(self.fill(order, minute=1), "pending")
        self.assertEqual(self.fill(order, minute=3), "rejected")
        record, = self.snapshot()["orders"]
        self.assertEqual(record["approval_policy"], "paper-infy-v1")
        self.assertEqual(record["execution_policy"], "paper-infy-cautious-v1")
        self.assertFalse(record["checks"]["position_cap"])
        self.assertEqual(self.snapshot()["ledger"], [])

    def test_no_closed_session_fill_and_final_expiry(self):
        order = self.order("window", minute=2)
        self.assertEqual(paper.fill(order,100_000,100_000,tick(1),tick(2),tick(0),tick(59)), "pending")
        self.assertEqual(paper.fill(order,100_000,100_000,tick(3),tick(3),tick(5),tick(59)), "pending")
        late = "2026-12-10T11:03:00+05:30"
        self.assertEqual(paper.fill(order,100_000,100_000,tick(59),late,tick(0),tick(59)), "expired")
        self.assertEqual(self.fill(order, minute=3), "expired")
        self.assertEqual(self.snapshot()["ledger"], [])

    def test_preexisting_fill_recovers_cost_and_full_sale_clears_basis(self):
        self.assertEqual(self.fill(self.order("buy")), "filled")
        before = self.snapshot()
        # A pre-004 account has only the original fill, account and order records.
        with storage.database() as db:
            db.execute("DELETE FROM sim_risk WHERE account=?", (self.account,))
            db.execute("DELETE FROM sim_positions WHERE account=?", (self.account,))
        self.assertEqual(self.snapshot()["positions"], before["positions"])
        order = self.order("sell", "sell", 80, minute=2)
        self.assertEqual(self.fill(order, minute=3), "filled")
        self.assertEqual(self.snapshot()["positions"], [])
        self.assertEqual(self.snapshot()["nav_inr"], self.snapshot()["cash_inr"])
        self.assertLess(self.snapshot()["nav_inr"], paper.DEPOSIT/100)

    def test_drift_and_partial_reduction(self):
        self.assertEqual(self.fill(self.order("buy")), "filled")
        self.event("valuation", "mark", 2, price=250_000, received=tick(2))
        refused = self.order("increase", qty=1, mark=250_000, minute=2)
        self.assertEqual(self.fill(refused, 3, 250_000), "rejected")
        exit_order = self.order("reduce", "sell", 5, 250_000, 3)
        self.assertEqual(self.fill(exit_order, 4, 250_000), "filled")
        position, = self.snapshot()["positions"]
        self.assertEqual(position["quantity"], 75)
        self.assertGreater(position["quantity"]*position["price_inr"]/self.snapshot()["nav_inr"], .10)
        self.assertGreater(self.snapshot()["ledger"][-1]["fee"], 0)

    def test_persistent_drawdown_and_reset(self):
        self.assertEqual(self.fill(self.order("buy", qty=98)), "filled")
        self.event("down", "mark", 2, price=500, received=tick(2))
        state = self.snapshot()
        self.assertEqual(state["status"], "Defensive")
        self.assertGreater(state["drawdown"], .08)
        storage.migrate()
        self.assertEqual(self.snapshot(), state)
        with self.assertRaisesRegex(ValueError, "drawdown_still_breached"):
            self.event("reset", "reset", 2, reason="Check after decline")
        self.event("up", "mark", 3, price=100_000, received=tick(3))
        self.assertTrue(self.snapshot()["defensive"])
        with self.assertRaisesRegex(ValueError, "fresh_valuation_required"):
            self.event("reset", "reset", 7, reason="Stale observation")
        self.event("fresh", "mark", 8, price=100_000, received=tick(8))
        self.event("reset", "reset", 8, reason="Operator reviewed recovered valuation")
        self.assertFalse(self.snapshot()["defensive"])
        self.assertEqual(self.snapshot()["peak_inr"], state["peak_inr"])

    def test_split_dividend_retry_and_unresolved_action(self):
        self.assertEqual(self.fill(self.order("buy")), "filled")
        before = self.snapshot()
        waiting = self.order("future", qty=1, minute=1)
        def apply_split(_):
            return self.event("split", "split", 2, numerator=2, denominator=1)
        with ThreadPoolExecutor(5) as pool:
            splits = list(pool.map(apply_split, range(5)))
        self.assertTrue(all(r == splits[0] for r in splits))
        after = self.snapshot()
        self.assertEqual(len(after["events"]), 1)
        self.assertEqual(after["nav_inr"], before["nav_inr"])
        self.assertEqual(after["positions"][0]["quantity"], 160)
        self.assertEqual(after["positions"][0]["average_cost_inr"] * 2, before["positions"][0]["average_cost_inr"])
        self.assertEqual(self.fill(waiting, minute=3), "cancelled")
        with self.assertRaisesRegex(ValueError, "event_conflict"):
            self.event("split", "split", 2, numerator=3, denominator=1)
        self.event("dividend","dividend",3,paise_per_share=400)
        dividend = self.snapshot()
        self.assertEqual(dividend["cash_inr"] - after["cash_inr"], 640)
        self.assertEqual(dividend["nav_inr"], before["nav_inr"])
        self.event("fractional-split","split",4,numerator=1,denominator=3)
        self.assertIsNone(self.snapshot()["nav_inr"])
        self.assertEqual(self.snapshot()["status"], "Halted data")
        self.assertEqual(self.fill(self.order("blocked",qty=1,minute=4), minute=5), "rejected")
        self.assertEqual(len(self.snapshot()["ledger"]), 1)


    def test_basket_sector_limits_and_portfolio_stresses(self):
        from desk import workflow
        run = storage.create(self.workspace, "fixture")
        run.update(fixture_basket=True,fixture_corporate_actions=True)
        workflow.execute(self.workspace, run)
        view = paper.snapshot(self.workspace, run["id"])
        orders = {order["symbol"]: order for order in view["orders"]}
        refused = orders["FIX-IT-C"]
        self.assertTrue(refused["checks"]["position_cap"])
        self.assertFalse(refused["checks"]["sector_cap"])
        self.assertFalse(refused["checks"]["stress_budget"])
        self.assertEqual(refused["status"], "rejected")
        self.assertEqual({entry["symbol"] for entry in view["ledger"]}, {"INFY", "FIX-IT-B", "FIX-BANK"})
        tech = view["sector_value_inr"]["Technology"]
        banks = view["sector_value_inr"]["Financials"]
        self.assertAlmostEqual(view["nav_inr"], view["cash_inr"] + tech + banks)
        self.assertAlmostEqual(view["stress_loss_inr"]["Technology decline"], tech * .25)
        self.assertAlmostEqual(view["stress_loss_inr"]["Financials decline"], banks * .25)
        self.assertAlmostEqual(view["stress_loss_inr"]["Demand slowdown"], tech * .2 + banks * .1)
        self.assertAlmostEqual(view["stress_loss_inr"]["Company gap"], 80_000 * .4)
        self.assertEqual(orders["FIX-BANK"]["status"], "filled")
        storage.migrate()
        self.assertEqual(paper.snapshot(self.workspace, run["id"]), view)

    def test_basket_rechecks_other_instruments_and_order_identity(self):
        self.assertEqual(self.fill(self.order("buy")), "filled")

        def bank_order(key, minute):
            return paper.propose(self.account,key,"buy",10,100_000,100_000,tick(minute),tick(59),symbol="FIX-BANK")

        first = bank_order("bank",2)
        with self.assertRaisesRegex(ValueError,"proposal_conflict"):
            self.order("bank",qty=10,minute=2)
        with self.assertRaisesRegex(ValueError,"observation_instrument_mismatch"):
            self.fill(first)
        self.assertEqual(paper.fill(first,100_000,100_000,tick(6),tick(6),tick(0),tick(59),symbol="FIX-BANK"),"pending")
        self.event("fresh-infy","mark",6,price=100_000,received=tick(6))
        self.assertEqual(paper.fill(first,100_000,100_000,tick(6),tick(6),tick(0),tick(59),symbol="FIX-BANK"),"filled")
        second = bank_order("another",7)
        self.event("large-infy-drift","mark",7,price=200_000,received=tick(7))
        self.assertEqual(paper.fill(second,100_000,100_000,tick(8),tick(8),tick(0),tick(59),symbol="FIX-BANK"),"rejected")
        unchanged = self.snapshot()
        self.assertEqual(len(unchanged["ledger"]),2)
        bank = next(p for p in unchanged["positions"] if p["symbol"] == "FIX-BANK")
        split = self.event("bank-split","split",9,numerator=2,denominator=1,symbol="FIX-BANK")
        self.assertEqual(split["symbol"],"FIX-BANK")
        self.assertEqual(split["basis_paise"],round(bank["cost_basis_inr"] * 100))
        self.assertEqual(self.snapshot()["nav_inr"],unchanged["nav_inr"])
        with self.assertRaisesRegex(ValueError,"event_conflict"):
            self.event("bank-split","split",9,numerator=2,denominator=1)
        stale = bank_order("late",15)
        self.assertEqual(next(o["checks"]["portfolio_marks_fresh"] for o in self.snapshot()["orders"] if o["id"] == stale), False)
