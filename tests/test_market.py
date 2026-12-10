from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from research.engine import reference
from sources import market, provider


class MarketIntakeTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 9, 14, tzinfo=timezone.utc)
        self.policy = dict(schema="market-rights-v1", provider="Unit test provider", source_host="example.invalid",
                           agreement_ref="SIMULATED-AGREEMENT", valid_from="2026-12-01T00:00:00Z",
                           valid_until="2027-01-01T00:00:00Z", products=sorted(market.PRODUCTS),
                           uses=sorted(market.REQUIRED_USES))
        source = dict(url="https://example.invalid/test-source", fixture=False)
        common = dict(source, session="2026-12-09", observed_at="2026-12-09T10:00:00Z",
                      available_at="2026-12-09T10:03:00Z")
        days = []
        for index in range(40):
            day = date(2026, 12, 8) + timedelta(days=index)
            days.append(dict(date=str(day), close_at=f"{day}T15:30:00+05:30" if day.weekday() < 5 else None))
        self.bundle = dict(schema="market-reference-v1", fixture=False, kind="observed", provider=self.policy["provider"],
            agreement_ref=self.policy["agreement_ref"],
            produced_at="2026-12-09T10:10:00Z",
            stock=dict(common, locator="Test INFY close", series="EQ", exchange="XNSE", isin="INE009A01021",
                       adjustment_basis="split_bonus_factors_at_resolution", symbol="INFY", value="100.25", unit="INR",
                       convention="official unadjusted close"),
            benchmark=dict(common, locator="Test index close", administrator="NSE Indices Limited", symbol="NIFTY 50",
                           value="20000", unit="points", convention="price index close"),
            calendar=dict(source, locator="Test calendar", version="unit-test-1", available_at="2026-12-01T09:00:00Z",
                          days=days, exchange="XNSE", segment="EQ", timezone="Asia/Kolkata", latest_completed_session="2026-12-09"))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.policy_path, self.bundle_path = (Path(tmp.name) / name for name in ("policy.json", "bundle.json"))
        with_env = patch.dict(os.environ, {"PRAMAAN_MODEL_PROVIDER": "gemini", "PRAMAAN_MARKET_POLICY_FILE": str(self.policy_path),
                                           "PRAMAAN_MARKET_BUNDLE_FILE": str(self.bundle_path)})
        with_env.start()
        self.addCleanup(with_env.stop)

    def publish(self):
        self.policy_path.write_text(json.dumps(self.policy))
        self.bundle_path.write_text(json.dumps(self.bundle))

    def test_operator_reference_contract_and_model_rights(self):
        self.publish()
        rows = market.collect_reference(self.now)
        self.assertEqual([r["kind"] for r in rows], ["price", "benchmark", "calendar"])
        self.assertTrue(all(r["fixture"] is False and r["shareable_with_model"] is False for r in rows))
        self.assertEqual(len({r["source_sha256"] for r in rows}), 1)
        ref = reference(rows, fixture=False)
        self.assertEqual((ref["stock_close"], ref["benchmark_close"], ref["session"]), (100.25, 20000, "2026-12-09"))
        self.assertGreaterEqual(len(ref["sessions"]), 20)
        self.policy["uses"].append("external_model_processing")
        self.policy["model_recipients"] = ["gemini"]
        self.publish()
        licensed = market.collect_reference(self.now)
        self.assertTrue(all(market.may_send_to_model(r, self.now) for r in licensed))
        with patch.dict(os.environ, {"PRAMAAN_MODEL_PROVIDER": "groq"}):
            self.assertFalse(market.may_send_to_model(licensed[0], self.now))
            self.policy["model_recipients"].append("groq")
            self.publish()
            self.assertFalse(market.may_send_to_model(licensed[0], self.now))
            self.assertTrue(all(market.may_send_to_model(r, self.now) for r in market.collect_reference(self.now)))
        self.policy["uses"].remove("external_model_processing")
        self.publish()
        self.assertFalse(market.may_send_to_model(licensed[0], self.now))

    def test_invalid_snapshot_admits_no_market_rows(self):
        cases = [
            ("", "produced_at", "2026-12-08T04:00:00Z"), ("", "fixture", True), ("", "kind", "synthetic"),
            ("", "produced_at", "2026-12-10T10:00:00Z"), ("", "provider", "another provider"),
            ("", "agreement_ref", "a different agreement"),
            ("stock", "session", "2026-12-08"), ("stock", "isin", "OTHER"), ("stock", "fixture", True),
            ("stock", "available_at", "2026-12-09T10:11:00Z"), ("stock", "observed_at", "2026-12-09T15:30:00"),
            ("stock", "observed_at", "2026-12-09T09:59:59Z"), ("stock", "value", "NaN"),
            ("benchmark", "unit", "INR"), ("benchmark", "convention", "total return"),
            ("benchmark", "url", "https://example.invalid/report?token=private"),
            ("calendar", "latest_completed_session", "2026-12-08"), ("calendar", "fixture", True),
            ("calendar", "days", self.bundle["calendar"]["days"][:21]),
            ("calendar", "days", self.bundle["calendar"]["days"][:5]+self.bundle["calendar"]["days"][6:]),
        ]
        for section, key, value in cases:
            with self.subTest(section=section, key=key):
                target = self.bundle[section] if section else self.bundle
                with patch.dict(target, {key:value}):
                    self.publish()
                    with self.assertRaises(market.MarketUnavailable):
                        market.collect_reference(self.now)
        del self.bundle["benchmark"]
        self.publish()
        with self.assertRaises(market.MarketUnavailable):
            market.collect_reference(self.now)

    def test_admission_clocks_and_rights(self):
        self.publish()
        with self.assertRaises(market.MarketUnavailable):
            market.collect_reference(datetime(2026, 12, 10, 10, 1, tzinfo=timezone.utc))
        for key, value in (("products", ["XNSE:INFY:EQ"]), ("uses", ["public_display"]),
                           ("valid_until", "2026-12-09T14:00:00Z")):
            with self.subTest(key=key), patch.dict(self.policy, {key:value}):
                self.publish()
                with self.assertRaises(market.MarketUnavailable):
                    market.collect_reference(self.now)

    def test_bound_and_disable(self):
        self.publish()
        self.bundle_path.write_bytes(b" " * (market.MAX_BYTES + 1))
        with self.assertRaises(market.MarketUnavailable):
            market.collect_reference(self.now)
        self.publish()
        self.bundle_path.write_text('{"schema":"a","schema":"b"}')
        with self.assertRaises(market.MarketUnavailable):
            market.collect_reference(self.now)
        with patch.dict(os.environ, {"PRAMAAN_MARKET_POLICY_FILE": ""}):
            with self.assertRaises(market.MarketUnavailable):
                market.collect_reference(self.now)

    def test_authorized_reference_stays_local_during_model_debate(self):
        from research.engine import analyze
        from unittest.mock import Mock
        self.publish()
        market_rows = market.collect_reference(self.now)
        # Use a disposable test double; no constructed price is sent to a provider.
        filing = dict(kind="filing", id="test-filing", text="A company filed annual revenue.",
                      url="https://example.invalid/filing", locator="annual statement", fixture=False,
                      title="Test filing", observed_at="2026-12-01T10:00:00Z", shareable_with_model=True)
        model = Mock()
        model.name, model.log = "test-only", []
        def select(stage, instruction, context, validate):
            for row in market_rows:
                self.assertNotIn(row["id"], json.dumps(context))
            if "evidence" in context:
                return validate({"choice":0,"evidence_ids":[filing["id"]]})
            if "choices" in context:
                return validate({"choice":0})
            if "peers" in context:
                return validate({"peer":0})
            return validate({"lead":0,"objection":1,"weights":[.4,.3,.3]})
        model.select.side_effect = select
        with patch("research.engine.Model", return_value=model):
            result = analyze([filing, *market_rows], "live")
        self.assertEqual(result["forecast"]["status"], "pending", result["limitations"])
        self.assertEqual(result["forecast"]["reference"]["stock_close"], 100.25)
        self.assertEqual(result["forecast"]["reference"]["next_session_close_at"],
                         next(row for row in market_rows if row["kind"] == "calendar")["next_session_close_at"])
        self.assertEqual(result["analysts"][2]["evidence_ids"], [])
        self.assertEqual(model.select.call_count, 7)

    def test_collection_entrypoint_keeps_fixture_and_reference_separate(self):
        self.publish()
        with patch.object(provider, "_filings", return_value=[]), patch.object(provider, "_news", return_value=[]), \
             patch.object(provider, "collect_reference", side_effect=lambda: market.collect_reference(self.now)) as feed:
            fixture = provider.collect("fixture")
            self.assertTrue(all(row["fixture"] is True for row in fixture))
            feed.assert_not_called()
            rows, gaps = provider.collect_detailed("live")
            self.assertEqual(gaps, [])
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(row["fixture"] is False for row in rows))

    def test_multi_company_bundle_selects_a_matching_granted_close(self):
        self.bundle["stocks"] = {"INFY": self.bundle.pop("stock")}
        self.bundle["stocks"]["MARUTI"] = dict(self.bundle["stocks"]["INFY"], symbol="MARUTI",
                                              isin="INE585B01010", locator="Test Maruti close", value="1000.75")
        self.policy["products"].append("XNSE:MARUTI:EQ")
        self.policy["uses"].append("external_model_processing")
        self.policy["model_recipients"] = ["gemini"]
        self.publish()
        def read_reference(*, symbol):
            return market.collect_reference(self.now, symbol=symbol)

        with patch.object(provider, "_news", return_value=[]), patch.object(provider, "collect_reference", side_effect=read_reference):
            rows, gaps = provider.collect_detailed("live", "MARUTI")
        self.assertEqual(gaps, [])
        prices = [row for row in rows if row["kind"] == "price"]
        self.assertEqual([row["symbol"] for row in prices], ["MARUTI"])
        self.assertEqual(reference(rows, fixture=False, symbol="MARUTI")["stock_close"], 1000.75)
        self.assertEqual(market.collect_reference(self.now)[0]["symbol"], "INFY")
        self.assertTrue(market.may_send_to_model(prices[0], self.now))
        self.bundle["stocks"]["MARUTI"]["isin"] = self.bundle["stocks"]["INFY"]["isin"]
        self.publish()
        with self.assertRaisesRegex(market.MarketUnavailable, "stock identity"):
            market.collect_reference(self.now, symbol="MARUTI")
        self.policy["products"].remove("XNSE:MARUTI:EQ")
        self.publish()
        self.assertFalse(market.may_send_to_model(prices[0], self.now))

    def test_reviewed_adverse_event_can_change_judgment_without_changing_the_reference(self):
        from research.engine import analyze
        from unittest.mock import Mock

        baseline = dict(kind="filing", id="annual", text="The issuer reported annual revenue.", fixture=False,
                        title="Annual filing", observed_at="2026-06-01T10:00:00Z", shareable_with_model=True,
                        url="https://example.invalid/annual", locator="Annual revenue")
        adverse = dict(baseline, id="quarter", text="The issuer reported a decline in quarterly profit.",
                       reviewed_development=True, observed_at="2026-12-09T12:00:00Z")
        self.publish()
        rows = market.collect_reference(self.now)
        model = Mock()
        model.name, model.log = "controlled-model", []

        def select(stage, instruction, context, validate):
            if "evidence" in context:
                return validate({"choice": 0, "evidence_ids": [context["evidence"][0]["id"]]})
            if "choices" in context:
                return validate({"choice": 0})
            if "peers" in context:
                return validate({"peer": 0})
            developments = context.get("reviewed_developments", [])
            if developments:
                self.assertEqual([row["id"] for row in developments], ["quarter"])
                with self.assertRaisesRegex(ValueError, "Invalid reviewed development references"):
                    validate({"lead": 0, "objection": 1, "weights": [.3, .2, .5], "development_ids": ["invented"]})
                return validate({"lead": 0, "objection": 1, "weights": [.3, .2, .5], "development_ids": ["quarter"]})
            return validate({"lead": 0, "objection": 1, "weights": [.6, .1, .3]})

        model.select.side_effect = select
        with patch("research.engine.Model", return_value=model):
            before = analyze([baseline, *rows], "live")["forecast"]
            updated = analyze([baseline, adverse, *rows], "live")
        after = updated["forecast"]
        self.assertEqual((before["p_outperform"], after["p_outperform"]), (.6, .3))
        self.assertEqual(before["event_id"], after["event_id"])
        self.assertNotEqual(before["revision_id"], after["revision_id"])
        self.assertEqual(before["reference"], after["reference"])
        self.assertEqual(updated["judge"]["applied_development_ids"], ["quarter"])
