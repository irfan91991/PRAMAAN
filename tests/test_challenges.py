from datetime import datetime, timedelta, timezone
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from desk import storage, workflow
from sources import provider


class ChallengeLineageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"DESK_DB":tmp.name+"/desk.sqlite", "GEMINI_API_KEY":""})
        env.start()
        self.addCleanup(env.stop)
        storage.migrate()
        self.workspace = storage.session(None)

    def run_desk(self, mode, parent=None, challenge=None):
        run = storage.create(self.workspace, mode, parent["id"] if parent else None, challenge)
        workflow.execute(self.workspace, run)
        return storage.get(self.workspace, run["id"])

    def fork(self, base, kind, text):
        return self.run_desk("replay", base, workflow.validate(kind, text))

    def test_actual_fixture_notice_retires_figure_and_dependencies_only_in_child(self):
        base = self.run_desk("fixture")
        notice, = json.loads((storage.ROOT/"fixtures/infosys-retractions.json").read_text())
        removed = self.fork(base, "remove", notice["supersedes"])
        child = self.fork(base, "url", notice["url"])
        self.assertEqual(child["challenge"]["decision"], "issuer_retraction")
        self.assertEqual(child["source_notices"], [notice])
        self.assertEqual(removed["challenge"]["decision"], "removed_from_comparison")
        self.assertEqual(removed["source_notices"], [])
        self.assertEqual(child["items"], removed["items"])
        self.assertFalse(any(c.get("calculation") for c in child["result"]["claims"]))
        self.assertEqual(child["result"]["risk"]["action"], "NO_ACTION")
        self.assertTrue(any(c.get("calculation") for c in base["result"]["claims"]))
        repeat = self.fork(child, "url", notice["url"])
        self.assertEqual(repeat["challenge"]["decision"], "already_in_snapshot")
        self.assertEqual(repeat["source_notices"], [notice])
        self.assertTrue(repeat["reused_decision"])
        self.assertEqual(storage.get(self.workspace,base["id"])["items"],base["items"])

    def test_future_wrong_period_and_removed_targets_cannot_change_decision(self):
        base = self.run_desk("fixture")
        amendment, = json.loads((storage.ROOT/"fixtures/infosys-amendments.json").read_text())
        for delta, reason in ((dict(amendment, observed_at="2027-01-01T12:00:00Z"), "outside_availability_window"),
                              (dict(amendment, period_start="2026-01-01"), "incompatible_revision")):
            with patch.object(provider, "verify_delta", return_value=[delta]):
                branch = self.fork(base,"url",amendment["url"])
            self.assertTrue(branch["reused_decision"])
            self.assertEqual(branch["challenge"]["excluded"][0]["reason"], reason)
        removed = self.fork(base,"remove",amendment["supersedes"])
        revised = self.fork(removed,"url",amendment["url"])
        self.assertTrue(revised["reused_decision"])
        self.assertEqual(revised["challenge"]["excluded"][0]["reason"], "unknown_revision_target")
        no_news = self.fork(base,"remove","fixture-infy-news")
        self.assertFalse(any(i["kind"] in {"news","sentiment"} for i in no_news["items"]))

    def test_rechecked_bulletin_replaces_passage_and_recalculates_tone(self):
        path = "/government/news/infosys-update"
        now = datetime.now(timezone.utc)
        def page(words, timestamp):
            item=dict(title="Official bulletin", base_path=path, first_published_at=provider.stamp(now-timedelta(days=3)),
                      public_updated_at=provider.stamp(timestamp),document_type="press_release",
                      details={"body":f"<p>Infosys {words}.</p>"})
            return json.dumps(item).encode()
        with patch.object(provider, "_read",return_value=page("reported growth", now-timedelta(days=2))):
            original, = provider._news_page(path)
        with patch.object(provider,"collect_detailed",return_value=([original,provider._tone([original])],[])):
            base = self.run_desk("live")
        with patch.object(provider, "_read",return_value=page("reported delays", now-timedelta(days=1))):
            child = self.fork(base,"url",original["url"])
        self.assertEqual(child["challenge"]["decision"], "corroborated")
        self.assertEqual(child["challenge"]["superseded"], [original["id"]])
        self.assertEqual(child["source_notices"], [])
        fresh, tone = child["items"]
        self.assertIn("delays",fresh["text"])
        self.assertIn("Negative",tone["text"])
        self.assertEqual(tone["source_ids"],fresh["id"])
        self.assertIn("Positive",base["items"][1]["text"])
        with patch.object(provider,"refresh_news_url",return_value=None):
            outage = self.fork(child,"url",original["url"])
        self.assertTrue(outage["reused_decision"])
        self.assertEqual(outage["challenge"]["decision"], "verification_unavailable")
        incomplete = dict(fresh, id="incomplete-new", eligible_passages_complete=False,
                          observed_at=provider.stamp(now-timedelta(hours=2)))
        with patch.object(provider,"refresh_news_url",return_value=[incomplete]):
            partial = self.fork(child,"url",original["url"])
        self.assertTrue(partial["reused_decision"])
        self.assertEqual(partial["challenge"]["decision"],"incomplete_verification")
        self.assertEqual(partial["items"],child["items"])

    def test_old_and_future_live_publications_excluded_at_freeze(self):
        now = datetime.now(timezone.utc)
        source = dict(id="old", kind="news", fixture=False, published_at=provider.stamp(now-timedelta(days=40)),
                      observed_at=provider.stamp(now-timedelta(days=1)))
        future = dict(source, id="future", observed_at=provider.stamp(now+timedelta(days=1)))
        with patch.object(provider,"collect_detailed",return_value=([source,future],[])):
            base = self.run_desk("live")
        self.assertEqual(base["items"], [])
        self.assertTrue(any("outside_news_lookback" in issue for issue in base["source_issues"]))
        self.assertTrue(any("outside_availability_window" in issue for issue in base["source_issues"]))

    def test_live_annual_amendment_requires_independent_accession_and_comparable_period(self):
        from desk import filing_challenge
        original = "0001193125-25-000002"
        amendment = "0001193125-25-000010"
        folder = "https://www.sec.gov/Archives/edgar/data/1067491/" + amendment.replace("-", "") + "/"
        metadata = dict(cik=1067491, filings={"recent": {
            "accessionNumber": [original, amendment], "form": ["20-F", "20-F/A"],
            "reportDate": ["2025-03-31"] * 2, "filingDate": ["2025-06-01", "2025-07-01"],
            "primaryDocument": ["annual.htm", "amended.htm"],
            "acceptanceDateTime": ["2025-06-01T18:00:00Z", "2025-07-01T16:34:00Z"]}})
        fact = dict(form="20-F", accn=original, val=1000, start="2024-04-01", end="2025-03-31", filed="2025-06-01")
        facts = dict(taxonomy="ifrs-full", cik=1067491, tag=provider.REVENUE_TAG, units={"USD": [fact]})
        with patch.object(provider, "_read", return_value=json.dumps(facts).encode()):
            old, = provider._filings()
        with patch.object(provider,"collect_detailed", return_value=([old], [])):
            base = self.run_desk("live")
        facts["units"]["USD"].append(dict(fact, form="20-F/A", accn=amendment, filed="2025-07-01", val=923))
        def reader(url):
            if url == filing_challenge.SUBMISSIONS:
                return json.dumps(metadata).encode()
            self.assertEqual(url, provider.SEC)
            return json.dumps(facts).encode()
        with patch.object(provider, "_read", side_effect=reader):
            child = self.fork(base, "url", folder + "amended.htm")
            repeated = self.fork(child, "url", folder + amendment + "-index.htm")
            wrong = self.fork(base, "url", folder + "unrelated-exhibit.htm")
            removed = self.fork(base, "remove", old["id"])
            restored = self.fork(removed, "url", folder + "amended.htm")
            metadata["filings"]["recent"]["acceptanceDateTime"][1] = "2099-07-01T16:34:00Z"
            future = self.fork(base, "url", folder + "amended.htm")
        self.assertEqual(child["challenge"]["superseded"], [old["id"]])
        self.assertEqual(child["challenge"]["decision"], "corroborated")
        revised, = child["items"]
        self.assertEqual((revised["value"], revised["form"], revised["supersedes"]), ("923", "20-F/A", old["id"]))
        self.assertEqual(revised["distribution_locator"], "/units/USD/1")
        self.assertEqual(revised["url"], folder + "amended.htm")
        self.assertEqual(repeated["challenge"]["decision"], "already_in_snapshot")
        self.assertEqual(wrong["challenge"]["decision"], "unverified")
        self.assertEqual(restored["challenge"]["excluded"][0]["reason"], "unresolved_filing_lineage")
        self.assertEqual(future["challenge"]["excluded"][0]["reason"], "outside_availability_window")
        for row in (repeated, wrong, restored, future):
            self.assertTrue(row["reused_decision"])
        self.assertEqual(storage.get(self.workspace,base["id"])["items"], [old])

    def test_method_versions_compared_for_recomputed_and_reused_legacy_snapshots(self):
        from research import engine, forecast
        base = self.run_desk("fixture")
        # Emulate a retained run from a prior build without the method_versions field.
        with storage.database() as db:
            stored = json.loads(db.execute("SELECT payload FROM runs WHERE id=?", (base["id"],)).fetchone()[0])
            del stored["method_versions"]
            old = stored["result"]
            old.update(prompt_version="previous-prompt", model_status="previous-model", model_calls=[
                dict(status="validated", provider="example", model="returned-model-v1", stage="Business analyst")])
            old["forecast"]["calculation_version"] = "previous-calculation"
            old["risk"]["policy_version"] = "previous-policy"
            db.execute("UPDATE runs SET payload=? WHERE id=?", (json.dumps(stored), base["id"]))
        child = self.fork(base, "url", "https://issuer.example/infosys/amendment-1")
        expected = {
            "prompt_version": ("previous-prompt", engine.PROMPT_VERSION),
            "model": ("previous-model", "deterministic fixture adapter"),
            "model_versions": (["example/returned-model-v1"], []),
            "calculation_version": ("previous-calculation", forecast.CALCULATION_VERSION),
            "risk_policy_version": ("previous-policy", "research-screen-v1"),
        }
        self.assertEqual(child["method_changes"], {k: {"before": a, "after": b} for k, (a, b) in expected.items()})
        repeat = self.fork(child, "evidence", "Test-only unsupported cargo claim.")
        self.assertTrue(repeat["reused_decision"])
        self.assertEqual(repeat["method_versions"], child["method_versions"])
        self.assertEqual(repeat["method_changes"], {})
        rejected = self.fork(base, "evidence", "Test-only unsupported cargo claim.")
        self.assertTrue(rejected["reused_decision"])
        self.assertEqual(rejected["method_versions"]["prompt_version"], "previous-prompt")
        self.assertEqual(rejected["method_changes"], {})
