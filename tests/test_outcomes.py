import os
import tempfile
import unittest
from unittest.mock import patch

from desk import outcomes, storage


class OutcomeHistoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, {"DESK_DB": directory.name + "/history.sqlite"})
        env.start()
        self.addCleanup(env.stop)
        storage.migrate()
        self.workspace = storage.session(None)

    def issue(self, revision, p, maturity, mode="live"):
        run = storage.create(self.workspace, mode)
        run.update(knowledge_cutoff=storage.now(), result={"forecast": {
            "mode": mode, "performance_eligible": mode == "live", "status": "pending",
            "reference": {"company": "INFY", "benchmark": "NIFTY 50", "stock_close": 100, "benchmark_close": 1000},
            "event_id": "test-event", "revision_id": revision, "p_outperform": p, "expected_maturity": maturity}})
        storage.save(run, "succeeded", "finished")
        return run["id"]

    def test_first_issue_calendar_revision_and_corrections(self):
        with patch("desk.storage.now", return_value="2026-11-01T13:00:00+00:00"):
            first = self.issue("original", .6, "2026-12-01")
            self.issue("original", .6, "2026-12-01")
            self.issue("revised", .8, "2026-12-02")
            self.issue("simulation", .99, "2026-12-02", "fixture")
            with self.assertRaisesRegex(ValueError, "Maturity"):
                outcomes.record(first, {"stock": None, "benchmark": None})
        with patch("desk.storage.now", return_value="2026-12-03T12:00:00+00:00"):
            self.issue("postdated", 1, "2026-12-02")
            missing = outcomes.record(first, {"stock": None, "benchmark": None})
            observation = dict(session="2026-12-02", as_of="2026-12-02T19:00:00+05:30",
                               fixture=False, source_url="https://example.org/test-only", locator="close")
            request = dict(stock=dict(observation, symbol="INFY", close=101, id="stock",
                                      adjustment_source_id="actions", split_bonus_price_factor=1),
                           benchmark=dict(observation, symbol="NIFTY 50", close=1000, id="index"),
                           previous_id=missing["id"], correction_reason="Closing observations arrived")
            correction = outcomes.record(first, request)
            self.assertEqual(outcomes.record(first, request), correction)
            self.assertEqual(correction["outcome"], 1)
            self.assertEqual(correction["calendar_revision"], "revised")
            with self.assertRaisesRegex(ValueError, "history changed"):
                outcomes.record(first, dict(request, correction_reason="Concurrent stale delivery"))
        report = outcomes.review(self.workspace, "test-event")
        self.assertEqual([r["prior_revision"] for r in report["revisions"]], [None, "original"])
        self.assertEqual(len(report["resolutions"]), 2)
        self.assertEqual(report["scoreboard"]["issued"], 1)
        self.assertAlmostEqual(report["scoreboard"]["brier"], .16)
        self.assertEqual(outcomes.review(storage.session(None))["scoreboard"]["issued"], 0)
