"""Operator-contract tests use invented observations in a disposable private database."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from desk import live_paper, storage
from sources import market


def stamp(clock):
    return "2026-12-10T" + clock + "+05:30"


class PaperDeliveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.policy = dict(schema="market-rights-v1", provider="test only", agreement_ref="test contract",
                           source_host="unit.example",valid_from=stamp("09:00:00"),valid_until=stamp("16:00:00"),
                           products=sorted(market.PRODUCTS | {"XNSE:INFY:EQ:1M","XNSE:INFY:CORPORATE_ACTIONS"}),
                           uses=sorted(market.REQUIRED_USES | {"paper_execution"}))
        (self.path/"grant.json").write_text(json.dumps(self.policy))
        self.enterContext(patch.dict(os.environ, dict(DESK_DB=str(self.path/"test.db"),
            PRAMAAN_MARKET_POLICY_FILE=str(self.path/"grant.json"), PRAMAAN_EXECUTION_FILE=str(self.path/"delivery.json"),
            PRAMAAN_PAPER_POLICY="paper-infy-v1")))
        self.clock = self.enterContext(patch("desk.storage.now",return_value=stamp("10:01:10")))
        storage.migrate()
        self.workspace = storage.session(None)
        self.run = self.issue("first")
        self.bar("10:00:00","10:01:00")

    def issue(self,revision,action="PROPOSE",mode="live",symbol="INFY"):
        run = storage.create(self.workspace,mode,symbol=symbol)
        run["items"] = [dict(kind="price",symbol="INFY",fixture=False,**{k:self.policy[k] for k in
                                                                        ("provider","agreement_ref","source_host")})]
        run["result"] = {"risk":{"action":action,"reason":"contract test"}, "forecast":{
            "mode":mode,"status":"pending","revision_id":revision,"event_id":"test-event","performance_eligible":mode=="live",
            "expected_maturity":"2027-01-12","reference":{"company":"INFY","benchmark":"NIFTY 50",
                "sessions":["2026-12-10"], "next_session_close_at":stamp("15:30:00")}}}
        storage.save(run,"succeeded","finished")
        return run["id"]

    def bar(self,start,end,**fields):
        value = dict(schema="live-paper-bar-v1",fixture=False,provider="test only",agreement_ref="test contract",
                     product="XNSE:INFY:EQ",isin="INE009A01021",price_unit="INR paise",volume_unit="shares per minute",
                     trading_status="trading",close_paise=100000,volume=100000,bar_start=stamp(start),bar_end=stamp(end),
                     available_at=stamp(end),session_open=stamp("09:15:00"),session_close=stamp("15:30:00"),
                     actions_from=stamp("09:15:00"),actions_through=stamp(end),actions=[],
                     url="https://unit.example/bars",locator="controlled contract row")
        (self.path/"delivery.json").write_text(json.dumps(dict(value,**fields)))

    def test_atomic_fill_and_retry_after_reopen(self):
        self.assertEqual(live_paper.process(self.run)["status"],"pending")
        self.assertEqual(live_paper.process(self.run)["status"],"pending")
        self.clock.return_value = stamp("10:03:15")
        self.bar("10:02:00","10:03:00")
        with ThreadPoolExecutor(2) as pool:
            deliveries = list(pool.map(live_paper.process,[self.run,self.run]))
        self.assertEqual([d["status"] for d in deliveries],["filled","filled"])
        storage.migrate()
        result = live_paper.snapshot(self.workspace)
        self.assertEqual(len(result["ledger"]),1)
        self.assertEqual(result["positions"][0]["quantity"],80)
        self.assertEqual(result["cash_inr"],1000000 + result["ledger"][0]["cash_delta"]/100)
        order, = result["orders"]
        self.assertEqual(order["approval_risk_inputs"]["held_shares"], 0)
        self.assertEqual(order["execution_risk_inputs"]["cash_paise"], 100000000)
        self.assertEqual(order["execution_risk_inputs"]["stress_after_inr"]["Company gap"], 32000)
        self.assertNotIn("approval_evidence", order)
        self.assertEqual(live_paper.snapshot(storage.session(None))["orders"],[])

    def test_active_policy_and_grant_checked_at_fill(self):
        live_paper.process(self.run)
        self.clock.return_value = stamp("10:03:15")
        self.bar("10:02:00","10:03:00")
        grant = self.path/"grant.json"
        grant.write_text(json.dumps(dict(self.policy,uses=sorted(market.REQUIRED_USES))))
        with self.assertRaisesRegex(ValueError,"rights"):
            live_paper.process(self.run)
        grant.write_text(json.dumps(self.policy))
        with patch.dict(os.environ,PRAMAAN_PAPER_POLICY="paper-infy-cautious-v1"):
            self.assertEqual(live_paper.process(self.run)["status"],"rejected")
        self.assertEqual(live_paper.snapshot(self.workspace)["ledger"],[])

    def test_isolation_invalid_bar_actions_and_expiry(self):
        for k,v in (("price_unit","rupees"),("volume_unit","shares per day"),("fixture",True),
                    ("trading_status","suspended"),("actions_through",stamp("09:55:00")),
                    ("session_close",stamp("16:00:00"))):
            self.bar("10:00:00","10:01:00",**{k:v})
            with self.assertRaises(ValueError):live_paper.process(self.run)
        self.bar("10:00:00","10:01:00")
        live_paper.process(self.run)
        with self.assertRaises(ValueError):live_paper.process(self.issue("other",mode="fixture"))
        self.clock.return_value=stamp("15:34:00")
        self.assertEqual(live_paper.process(self.run)["status"],"expired")

    def test_new_no_action_supersedes_outstanding_intention(self):
        live_paper.process(self.run)
        self.clock.return_value=stamp("10:02:10")
        newer=self.issue("second","NO_ACTION")
        self.assertEqual(live_paper.process(newer)["status"],"no_action")
        self.assertEqual(live_paper.process(self.run)["status"],"superseded")
        self.assertEqual(live_paper.process(newer)["status"],"no_action")
        self.assertEqual(live_paper.snapshot(self.workspace)["ledger"],[])

    def test_canonical_retry_and_conflicting_risk_payload(self):
        approved = live_paper.process(self.run)
        self.clock.return_value = stamp("10:01:15")
        same = self.issue("first")
        self.assertEqual(live_paper.process(self.run)["status"],"pending")
        self.assertEqual(live_paper.process(same)["id"],approved["id"])
        self.clock.return_value = stamp("10:01:20")
        conflict = self.issue("first",action="NO_ACTION")
        with self.assertRaisesRegex(ValueError,"conflict"):
            live_paper.process(conflict)

    def test_conflicting_duplicate_cannot_create_the_first_order(self):
        self.clock.return_value = stamp("10:01:20")
        conflict = self.issue("first", action="NO_ACTION")
        with self.assertRaisesRegex(ValueError, "conflict"):
            live_paper.process(conflict)
        self.assertEqual(live_paper.snapshot(self.workspace)["orders"], [])

    def test_newer_different_issuer_cannot_supersede_an_infy_order(self):
        self.assertEqual(live_paper.process(self.run)["status"], "pending")
        self.clock.return_value = stamp("10:02:10")
        peer = self.issue("peer", action="NO_ACTION", symbol="TCS")
        with self.assertRaisesRegex(ValueError, "root live INFY"):
            live_paper.process(peer)
        self.clock.return_value = stamp("10:03:15")
        self.bar("10:02:00", "10:03:00")
        self.assertEqual(live_paper.process(self.run)["status"], "filled")

    def test_revoked_grant_rolls_back_action_and_order_cancellation(self):
        live_paper.process(self.run)
        self.clock.return_value = stamp("10:03:15")
        self.bar("10:02:00", "10:03:00")
        live_paper.process(self.run)
        self.clock.return_value = stamp("10:05:15")
        self.bar("10:04:00", "10:05:00", close_paise=90000)
        next_run = self.issue("r2")
        live_paper.process(next_run)
        self.clock.return_value = stamp("10:07:15")
        dividend = dict(id="revoked", kind="dividend", effective_at=stamp("10:06:00"),
                        published_at=stamp("10:00:00"), paise_per_share=1)
        self.bar("10:06:00", "10:07:00", actions=[dividend])
        original_reader = market._read_file
        grant_path = str(self.path / "grant.json")
        reads = 0

        def revoke_on_recheck(path):
            nonlocal reads
            data, digest = original_reader(path)
            if path == grant_path:
                reads += 1
                if reads == 2:
                    data["uses"].remove("paper_execution")
            return data, digest

        before = live_paper.snapshot(self.workspace)
        with patch("desk.live_paper.market._read_file", side_effect=revoke_on_recheck):
            with self.assertRaisesRegex(ValueError, "rights"):
                live_paper.process(next_run)
        self.assertEqual(live_paper.snapshot(self.workspace), before)
        self.assertEqual(live_paper.process(next_run)["status"], "cancelled")

    def test_changed_bar_or_gap_in_action_history_cannot_fill(self):
        live_paper.process(self.run)
        self.bar("10:00:00","10:01:00",close_paise=1)
        with self.assertRaisesRegex(ValueError,"Corrected"):
            live_paper.process(self.run)
        self.clock.return_value=stamp("10:03:15")
        self.bar("10:02:00","10:03:00",actions_from=stamp("10:02:00"))
        with self.assertRaisesRegex(ValueError,"history"):
            live_paper.process(self.run)
        self.assertEqual(live_paper.snapshot(self.workspace)["ledger"],[])

    def test_corporate_action_entitlement_and_repeated_delivery(self):
        live_paper.process(self.run)
        self.clock.return_value=stamp("10:03:15")
        self.bar("10:02:00","10:03:00")
        live_paper.process(self.run)
        self.clock.return_value=stamp("10:05:15")
        next_run=self.issue("r2","NO_ACTION")
        dividend=dict(id="divid",kind="dividend",effective_at=stamp("10:04:00"),
                      published_at=stamp("10:00:00"),paise_per_share=100)
        split=dict(id="split",kind="split",effective_at=stamp("10:04:05"),
                   published_at=stamp("10:00:00"),numerator=2,denominator=1)
        self.bar("10:04:00","10:05:00",close_paise=50000, actions=[dividend,split])
        before=live_paper.snapshot(self.workspace)
        self.assertEqual(live_paper.process(next_run)["status"],"no_action")
        after=live_paper.snapshot(self.workspace)
        self.assertEqual(after["cash_inr"],before["cash_inr"]+80)
        self.assertEqual(after["positions"][0]["quantity"],160)
        self.clock.return_value=stamp("10:05:20")
        live_paper.process(self.issue("r3","NO_ACTION"))
        self.assertEqual(live_paper.snapshot(self.workspace)["cash_inr"],after["cash_inr"])

    def test_defensive_reset_requires_recovery_and_persists_peak(self):
        live_paper.process(self.run)
        self.clock.return_value=stamp("10:03:15")
        self.bar("10:02:00","10:03:00")
        live_paper.process(self.run)
        with storage.database() as db:
            db.execute("UPDATE live_books SET defensive=1 WHERE workspace=?", (self.workspace,))
            db.execute("UPDATE accounts SET peak_paise=115000000 WHERE workspace=?", (self.workspace,))
        with self.assertRaisesRegex(ValueError,"Drawdown"):
            live_paper.reset_defensive(self.workspace,"operator test")
        self.clock.return_value=stamp("10:04:15")
        self.bar("10:03:00","10:04:00",close_paise=200000)
        self.assertEqual(live_paper.reset_defensive(self.workspace,"operator test")["status"],"reset")
        self.assertEqual(live_paper.snapshot(self.workspace)["peak_inr"],1150000)

    def test_mark_between_runs_and_unresolved_correction(self):
        live_paper.process(self.run)
        self.clock.return_value=stamp("10:03:15")
        self.bar("10:02:00","10:03:00")
        live_paper.process(self.run)
        self.clock.return_value=stamp("10:04:15")
        dividend=dict(id="income",kind="dividend",effective_at=stamp("10:04:00"),
                      published_at=stamp("10:00:00"),paise_per_share=100)
        self.bar("10:03:00","10:04:00",actions=[dividend])
        self.assertEqual(live_paper.mark(self.workspace)["status"],"marked")
        marked=live_paper.snapshot(self.workspace)
        live_paper.mark(self.workspace)
        self.assertEqual(live_paper.snapshot(self.workspace)["version"],marked["version"])
        self.clock.return_value=stamp("10:05:15")
        self.bar("10:04:00","10:05:00",actions=[dict(dividend,paise_per_share=110)])
        self.assertEqual(live_paper.mark(self.workspace)["status"],"halted")
        halted=live_paper.snapshot(self.workspace)
        self.assertIsNone(halted["nav_inr"])
        self.assertEqual(halted["cash_inr"],marked["cash_inr"])

    def test_worker_revisits_pending_once_and_hides_future_valuation(self):
        from datetime import datetime
        from desk import paper_worker
        with patch("desk.paper_worker.datetime") as runtime:
            runtime.now.return_value = datetime.fromisoformat(stamp("10:03:10"))
            cursor = paper_worker.advance()
            self.assertEqual(live_paper.snapshot(self.workspace)["orders"][0]["status"],"pending")
            self.clock.return_value = stamp("10:03:10")
            self.bar("10:02:00","10:03:00")
            cursor = paper_worker.advance(cursor)
            paper_worker.advance(cursor)
        self.assertEqual(len(live_paper.snapshot(self.workspace)["ledger"]),1)
        self.clock.return_value = stamp("10:02:59")
        self.assertIsNone(live_paper.snapshot(self.workspace)["nav_inr"])

    def test_action_cancels_order_and_persists_crossed_drawdown(self):
        live_paper.process(self.run)
        self.clock.return_value=stamp("10:03:15")
        self.bar("10:02:00","10:03:00")
        live_paper.process(self.run)
        # A smaller mark gives the fresh research decision a new buy intention.
        self.clock.return_value=stamp("10:05:15")
        self.bar("10:04:00","10:05:00",close_paise=90000)
        next_run=self.issue("r2")
        self.assertEqual(live_paper.process(next_run)["status"],"pending")
        self.clock.return_value=stamp("10:07:15")
        dividend=dict(id="divid",kind="dividend",effective_at=stamp("10:06:00"),
                      published_at=stamp("10:00:00"),paise_per_share=1)
        self.bar("10:06:00","10:07:00",close_paise=1,actions=[dividend])
        self.assertEqual(live_paper.process(next_run)["status"],"cancelled")
        state=live_paper.snapshot(self.workspace)
        self.assertGreaterEqual(state["drawdown"],.08)
        self.assertTrue(state["defensive"])
        self.clock.return_value=stamp("10:08:15")
        self.bar("10:07:00","10:08:00",close_paise=100000,actions=[dividend])
        self.assertEqual(live_paper.mark(self.workspace)["status"],"defensive")
