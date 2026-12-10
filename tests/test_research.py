import os
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from research.engine import analyze
from research.forecast import calculate


def inputs(fixture=True):
    start = date(2026, 12, 9)
    days = [start + timedelta(days=i) for i in range(35)]
    records = [
        dict(kind="filing", text="Example consolidated quarterly revenue was INR 20 crore."),
        dict(kind="price", text="Closing price was INR 500.", symbol="INFY", currency="INR", session=str(start), value="500"),
        dict(kind="benchmark", text="Price index closed at 20000.", symbol="NIFTY 50", currency="points", session=str(start), value="20000"),
        dict(kind="calendar", text="Synthetic weekdays.", sessions=",".join(str(d) for d in days if d.weekday() < 5)),
    ]
    for period, value in ((2025, "100"), (2026, "105")):
        records.append(dict(kind="filing", metric="revenue", value=value, period_start=f"{period}-07-01",
                            period_end=f"{period}-09-30", currency="INR", basis="consolidated", unit="INR crore",
                            text=f"Revenue for the quarter ended September {period} was {value} crore."))
    return [dict(id=r["kind"] + str(index), fixture=fixture, url="https://example.invalid/source",
                 observed_at="2026-12-09T10:00:00Z", locator="row 1", title="Example", **r) for index, r in enumerate(records)]


class ResearchTests(unittest.TestCase):
    def test_filing_outlook_keeps_market_and_fixture_inputs_separate(self):
        from research.engine import filing_outlook

        rows = [dict(row, period_start=row["period_end"][:4] + "-01-01", period_end=row["period_end"][:4] + "-12-31")
                for row in inputs(fixture=False) if row.get("metric") == "revenue"]
        early = "2026-10-02T12:00:00Z"
        self.assertIsNone(filing_outlook(rows, "INFY", early))
        as_of = "2027-04-02T12:00:00Z"
        base = filing_outlook(rows, "INFY", as_of)
        self.assertEqual((base["target_start"], base["target_end"], base["years"]), ("2027-01-01", "2027-12-31", 1))
        self.assertAlmostEqual(float(base["projected_value"]), 110.25)
        changed = filing_outlook(rows, "INFY", as_of, "growth -5 percentage points")
        self.assertEqual(changed["event_id"], base["event_id"])
        self.assertEqual(float(changed["projected_value"]), 105)
        self.assertIsNone(filing_outlook([dict(row, fixture=True) for row in rows], "INFY", as_of))
        later = filing_outlook(rows, "INFY", "2028-02-01T12:00:00Z")
        self.assertEqual((later["target_end"], later["years"]), ("2028-12-31", 2))

    def test_fixture(self):
        result = analyze(inputs(), "fixture")
        self.assertEqual(result["status"], "fixture", result["limitations"])
        self.assertEqual(len(result["analysts"]), 3)
        self.assertEqual(len(result["cross_examination"]), 3)
        self.assertEqual(result["risk"]["action"], "PROPOSE")
        forecast = result["forecast"]
        self.assertEqual(forecast["p_outperform"], .55)
        self.assertFalse(forecast["performance_eligible"])
        self.assertEqual((forecast["weight_sensitivity"]["low"], forecast["weight_sensitivity"]["high"]),
                         (.45, .65))
        self.assertEqual(forecast["expected_maturity"], "2027-01-06")
        self.assertTrue(any(row["status"] == "missing" for row in result["dossier"]))

    def test_cash_conversion_matches_the_filing_vintage_and_period(self):
        from research.engine import claims_for
        flow = dict(inputs()[4], kind="cashflow", metric="operating_cash_flow", cik="issuer",
                    accession="annual-release", value="120", id="cash")
        profit = dict(flow, kind="filing", metric="net_profit", value="100", id="profit")
        def ratios(*rows):
            return [c for c in claims_for(rows) if c.get("calculation")]
        ratio, = ratios(flow, profit)
        self.assertEqual(ratio["evidence_ids"], ["cash", "profit"])
        self.assertEqual(float(ratio["calculation"]["value"]), 120)
        asset = dict(profit, metric="current_assets", period_type="instant", value="150")
        asset.pop("period_start")
        debt = dict(asset, id="current-debt", metric="current_liabilities", value="100")
        (liquidity,) = ratios(asset, debt)
        self.assertEqual(liquidity["calculation"]["value"], "1.5")
        self.assertFalse(ratios(asset, dict(debt, period_type="duration")))
        for changed in ({"period_start": "2025-01-01"}, {"period_type": "instant"}, {"currency":"USD"}, {"accession":"restated"},
                        {"value":"0"}, {"value":"NaN"}):
            self.assertEqual(ratios(flow, dict(profit, **changed)), [])
        self.assertEqual(ratios(flow, profit, dict(profit, id="duplicate")), [])

    def test_quantified_scenario(self):
        base = analyze(inputs(), "fixture")
        branch = analyze(inputs(), "hypothetical", "stock return -6 percentage points")
        self.assertEqual(branch["forecast"]["p_outperform"], 0)
        self.assertEqual(branch["forecast"]["weight_sensitivity"]["high"], 0)
        self.assertNotEqual(base["forecast"]["event_id"], branch["forecast"]["event_id"])
        self.assertEqual(branch["risk"]["action"], "NO_ACTION")

    def test_abstentions_and_scope(self):
        for records in (inputs()[:2], [r for r in inputs() if r["kind"] != "filing"]):
            self.assertIsNone(analyze(records, "fixture")["forecast"]["p_outperform"])
        self.assertIsNone(analyze(inputs(), "hypothetical", "Assume higher funding costs")["forecast"]["p_outperform"])
        with self.assertRaises(ValueError):
            analyze(inputs(), "live", "An allegation")
        self.assertEqual(analyze(inputs(), "live")["claims"], [])

    def test_missing_key_and_invalid_model_inputs(self):
        with patch.dict(os.environ, {}, clear=True):
            report = analyze(inputs(False), "live")
        self.assertIn("GROQ_API_KEY", report["forecast"]["reason"])
        self.assertEqual(report["model_calls"], [])
        cases = [(float("nan"), .45), (True, .45), (.20, .45), (-.1, 1.1)]
        outcomes = analyze(inputs(), "fixture")["forecast"]["outcomes"]
        for w1, w2 in cases:
            with self.subTest(weights=(w1, w2)), self.assertRaises(ValueError):
                calculate([dict(outcomes[0], weight=w1), dict(outcomes[1], weight=w2)])

    def test_strict_ties_and_reproducibility(self):
        run = analyze(inputs(), "fixture")
        self.assertEqual(run, analyze(inputs(), "fixture"))
        outcomes = [dict(o, stock_return=o["benchmark_return"]) for o in run["forecast"]["outcomes"]]
        self.assertEqual(calculate(outcomes)["p_outperform"], 0)
        items = inputs()
        items[2]["session"] = "2026-12-08"
        self.assertEqual(analyze(items, "fixture")["forecast"]["status"], "withheld")

    def test_live_selections_and_invalid_citations(self):
        from research.debate import debate
        class ModelDouble:
            def __init__(self, bad=False):
                self.calls = []
                self.bad = bad

            def select(self, stage, instruction, context, validate):
                self.calls.append(stage)
                if "evidence" in context:
                    return validate({"choice": 1, "evidence_ids": ["missing" if self.bad else context["evidence"][0]["id"]]})
                if "peers" in context:
                    return validate({"peer": 0})
                return validate({"lead": 0, "objection": 1, "weights": [.3, .3, .4]})

        model = ModelDouble()
        _, _, _, outcomes = debate(inputs(False), None, model)
        self.assertEqual(len(model.calls), 7)
        self.assertEqual(calculate(outcomes)["p_outperform"], .3)
        with self.assertRaises(ValueError):
            debate(inputs(False), None, ModelDouble(bad=True))

    def test_correction_and_scoring(self):
        from research.evaluation import resolve, scoreboard
        original = analyze(inputs(), "fixture")["forecast"]
        live = dict(original, mode="live", performance_eligible=True)
        date = original["expected_maturity"]
        a = {"close": 250, "session": date, "id": "a", "as_of": date + "T16:00:00+05:30", "fixture": False,
             "symbol": "INFY", "split_bonus_price_factor": 2, "adjustment_source_id": "split"}
        b = dict(a, close=20000, symbol="NIFTY 50", id="b")
        missing = resolve(live, dict(a, session="2026-12-10"), b)
        correct = resolve(live, a, b, [missing], "Exact maturity close published")
        self.assertEqual((missing["status"], correct["outcome"]), ("unresolved", 0))
        scores = scoreboard([original, live, dict(live, p_outperform=.99)], [missing, correct])
        self.assertEqual(scores["resolved"], 1)
        self.assertAlmostEqual(scores["brier"], .55**2)
        self.assertEqual(scores["fixture_excluded"], 1)
        self.assertEqual(scores["bins"][0]["count"], 1)

    def test_fixture_restatement_lineage(self):
        from pathlib import Path
        import json
        fixtures = Path(__file__).resolve().parents[1] / "fixtures"
        original = json.loads((fixtures / "infosys.json").read_text())
        correction = json.loads((fixtures / "infosys-amendments.json").read_text())[0]
        before = analyze(original, "fixture")
        after = analyze(original + [correction], "fixture")
        self.assertGreater(before["forecast"]["p_outperform"], after["forecast"]["p_outperform"])
        self.assertEqual(after["risk"]["action"], "NO_ACTION")
        derived = next(c for c in after["claims"] if c.get("calculation"))
        self.assertIn(correction["id"], derived["evidence_ids"])
        self.assertNotIn(correction["supersedes"], derived["evidence_ids"])
        self.assertEqual(derived["calculation"]["value"], "-5.00")

    def test_calendar_revision_preserves_reference(self):
        records = inputs()
        base = analyze(records, "fixture")["forecast"]
        cal = records[3]
        sessions = cal["sessions"].split(",")
        # Exchange removes a previously planned session.
        sessions.pop(3)
        cal["sessions"] = ",".join(sessions)
        revised = analyze(records, "fixture")["forecast"]
        self.assertEqual(base["event_id"], revised["event_id"])
        self.assertEqual(base["reference"]["session"], revised["reference"]["session"])
        self.assertNotEqual(base["revision_id"], revised["revision_id"])
        self.assertLess(base["expected_maturity"], revised["expected_maturity"])

    def test_incompatible_financial_context(self):
        from research.engine import annual_change
        for key, value in (("symbol", "OTHER"), ("basis", "standalone"), ("unit", "INR lakh"), ("currency", "USD"),
                           ("period_start", "2026-04-01"), ("value", "NaN")):
            rows = inputs()
            rows[-1][key] = value
            with self.subTest(field=key):
                self.assertIsNone(annual_change(rows, "revenue"))

    def test_model_provider_request_contracts(self):
        import json
        from io import BytesIO
        from unittest.mock import Mock
        from research.model import Model
        for provider, model_name in (("gemini", "test-model"), ("openai", "test-model"),
                                     ("groq", "openai/gpt-oss-120b")):
            with self.subTest(provider=provider), patch.dict(os.environ, {
                "PRAMAAN_MODEL_PROVIDER": provider, "PRAMAAN_MODEL": model_name,
                f"{provider.upper()}_API_KEY": "test-only",
            }, clear=True):
                model = Model()
                gemini_response = {"candidates": [{"finishReason": "STOP", "content": {"parts": [
                    {"thought": True, "text": "excluded"}, {"text": '{"choice":1}'}]}}],
                    "usageMetadata": {"totalTokenCount": 45}}
                chat_response = {"choices": [{"finish_reason": "stop", "message": {"content": '{"choice":1}'}}],
                                 "usage": {"total_tokens": 45}}
                result = gemini_response if provider == "gemini" else chat_response
                model.opener = Mock()
                model.opener.open.return_value = BytesIO(json.dumps(result).encode())
                choice = model.select("test", "Return a choice.", {"choices": ["a", "b"]}, lambda d: d["choice"])
                self.assertEqual(choice, 1)
                req = model.opener.open.call_args.args[0]
                self.assertNotIn("test-only", req.full_url)
                self.assertNotIn("test-only", req.data.decode())
                self.assertEqual(model.log[0]["tokens"], 45)
                payload = json.loads(req.data)
                if provider == "gemini":
                    self.assertIn(":generateContent", req.full_url)
                    self.assertIn(("X-goog-api-key", "test-only"), req.header_items())
                    self.assertEqual(payload["generationConfig"]["responseMimeType"], "application/json")
                else:
                    self.assertEqual(req.get_header("Authorization"), "Bearer test-only")
                    self.assertEqual(payload["response_format"], {"type": "json_object"})
                if provider == "groq":
                    self.assertEqual(req.full_url, "https://api.groq.com/openai/v1/chat/completions")
                    self.assertTrue(req.get_header("User-agent").startswith("PRAMAAN/"))
                    self.assertEqual(payload["model"], model_name)
                    self.assertEqual(payload["reasoning_effort"], "low")

    def test_groq_retry_after_fits_the_model_deadline(self):
        from io import BytesIO
        import json
        from urllib.error import HTTPError
        from unittest.mock import Mock
        from research.model import Model, ModelUnavailable

        for retry_after in ("3", "3600"):
            with self.subTest(retry_after=retry_after), patch.dict(os.environ, {"GROQ_API_KEY": "test-only"}, clear=True), \
                 patch("research.model.sleep") as sleep:
                model = Model()
                payload = {"choices": [{"finish_reason": "stop", "message": {"content": '{"choice":1}'}}]}
                response = BytesIO(json.dumps(payload).encode())
                error = HTTPError(None, 429, "Rate limit", {"Retry-After": retry_after}, None)
                model.opener.open = Mock(side_effect=[error, response])
                if retry_after == "3":
                    self.assertEqual(model.select("test", "Choose.", {}, lambda value: value["choice"]), 1)
                    sleep.assert_called_once_with(3)
                    self.assertEqual([call["status"] for call in model.log], ["HTTP 429", "validated"])
                else:
                    with self.assertRaisesRegex(ModelUnavailable, "HTTP 429"):
                        model.select("test", "Choose.", {}, lambda value: value["choice"])
                    sleep.assert_not_called()
                    model.opener.open.assert_called_once()

    def test_news_only_live_debate_withholds_forecast(self):
        from unittest.mock import Mock
        from sources.provider import collect

        news = next(item for item in collect("fixture") if item["kind"] == "news")
        bulletin = dict(news, fixture=False, shareable_with_model=True)
        def choose(stage, instruction, context, validate):
            if "evidence" in context:
                self.assertEqual(len(context["choices"]), 1)
                return validate({"choice": 0, "evidence_ids": [bulletin["id"]]})
            if "choices" in context:
                return validate({"choice": 0})
            if "peers" in context:
                return validate({"peer": 0})
            return validate({"lead": 0, "objection": 0, "weights": [.4, .2, .4]})
        model = Mock()
        model.name, model.log = "test-model", []
        model.select.side_effect = choose
        with patch("research.engine.Model", return_value=model):
            result = analyze([bulletin], "live")
        self.assertEqual(result["forecast"]["status"], "withheld")
        self.assertEqual(result["risk"]["action"], "NO_ACTION")
        self.assertEqual(result["judge"]["evidence_ids"], [bulletin["id"]])
        self.assertEqual(result["analysts"][0]["evidence_ids"], [])

    def test_fixture_with_actual_model_path_does_not_replace_judge_weights(self):
        from unittest.mock import Mock
        from sources.provider import collect

        def choose(stage, instruction, context, validate):
            if "evidence" in context:
                return validate({"choice": 0, "evidence_ids": [context["evidence"][0]["id"]]})
            if "peers" in context:
                return validate({"peer": 0})
            return validate({"lead": 0, "objection": 1, "weights": [.12, .38, .50]})

        double = Mock()
        double.name, double.log = "test-model", []
        double.select.side_effect = choose
        with patch("research.engine.Model", return_value=double):
            result = analyze(collect("fixture"), "fixture", verify_fixture_model=True)
        self.assertEqual(double.select.call_count, 7)
        self.assertEqual(result["forecast"]["p_outperform"], .12)
        self.assertEqual(result["forecast"]["mode"], "fixture")
        self.assertFalse(result["forecast"]["performance_eligible"])
