"""Material decision identity and source-lineage regressions."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from desk import storage, workflow
from sources import provider


class MaterialInputTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        settings = patch.dict(os.environ, {"DESK_DB": tmp.name + "/desk.sqlite", "GROQ_API_KEY": "", "GEMINI_API_KEY": ""})
        settings.start()
        self.addCleanup(settings.stop)
        storage.migrate()
        self.workspace = storage.session(None)

    def execute(self, mode, parent=None, challenge=None):
        run = storage.create(self.workspace, mode, parent["id"] if parent else None, challenge)
        workflow.execute(self.workspace, run)
        return storage.get(self.workspace, run["id"])

    def test_material_identity_ignores_retrieval_clock_and_order(self):
        rows = provider.collect("fixture")
        versions = {"risk_policy_version": "p1"}
        retried = [dict(row, retrieved_at="2027-01-01T00:00:00Z") for row in reversed(rows)]
        def digest(items, origin="fixture", scenario=None, methods=versions):
            return workflow.material_fingerprint(items, origin, scenario, methods)
        self.assertNotEqual(workflow.fingerprint(rows), workflow.fingerprint(retried))
        self.assertEqual(digest(rows), digest(retried))
        for changed in (dict(value="1001"), dict(observed_at="2026-12-09T10:01:00Z"),
                        dict(shareable_with_model=False), dict(locator="different")):
            self.assertNotEqual(digest(rows), digest([dict(rows[0], **changed)] + rows[1:]))
        self.assertNotEqual(digest(rows), digest(rows, origin="live"))
        self.assertNotEqual(digest(rows), digest(rows, scenario="shock"))
        self.assertNotEqual(digest(rows), digest(rows, methods={"risk_policy_version": "p2"}))

    def test_duplicate_news_keeps_provenance_and_reuses_decision(self):
        timestamp = provider.stamp(datetime.now(timezone.utc) - timedelta(days=1))
        first = dict(id="news-one", kind="news", publisher="GOV.UK", fixture=False,
                     observed_at=timestamp, published_at=timestamp, text="Infosys reported growth.",
                     locator="paragraph 1", title="Bulletin", url="https://www.gov.uk/government/news/first",
                     shareable_with_model=True)
        duplicate = dict(first, id="news-two", url="https://www.gov.uk/government/news/second",
                         text="Infosys reported   growth.")
        with patch.object(provider, "collect_detailed", return_value=([first, provider._tone([first])], [])):
            parent = self.execute("live")
        with patch.object(provider, "verify_delta", return_value=[duplicate]):
            child = self.execute("replay", parent, workflow.validate("url", duplicate["url"]))
        self.assertEqual(child["duplicate_news"], {duplicate["id"]: first["id"]})
        self.assertEqual(child["challenge"]["decision"], "duplicate_bulletin")
        self.assertTrue(child["reused_decision"])
        self.assertEqual(child["material_input_fingerprint"], parent["material_input_fingerprint"])
        self.assertNotEqual(child["snapshot_hash"], parent["snapshot_hash"])
        self.assertIn(duplicate, child["items"])
        tone, = [row for row in child["items"] if row["kind"] == "sentiment"]
        self.assertEqual(tone["source_ids"], first["id"])
        self.assertIn("1 positive", tone["text"])
        removal = self.execute("replay", child, workflow.validate("remove", first["id"]))
        self.assertFalse(removal["reused_decision"])
        self.assertEqual(removal["duplicate_news"], {})
        self.assertEqual(next(i for i in removal["items"] if i["kind"] == "sentiment")["source_ids"], duplicate["id"])
        self.assertEqual(storage.get(self.workspace, parent["id"])["items"], parent["items"])

    def test_competing_filing_revisions_are_excluded_together(self):
        base = self.execute("fixture")
        amendment, = json.loads((storage.ROOT / "fixtures/infosys-amendments.json").read_text())
        competing = dict(amendment, id="another-revision", value="777")
        with patch.object(provider, "verify_delta", return_value=[amendment, competing]):
            child = self.execute("replay", base, workflow.validate("url", amendment["url"]))
        self.assertTrue(child["reused_decision"])
        self.assertEqual(child["challenge"]["decision"], "conflicting_evidence")
        self.assertEqual(child["items"], base["items"])
        self.assertEqual({r["reason"] for r in child["challenge"]["excluded"]}, {"competing_filing_revisions"})

    def test_duplicate_identity_does_not_hide_changed_value(self):
        row = dict(id="same", kind="filing", value="100")
        with self.assertRaisesRegex(ValueError, "Conflicting records"):
            workflow.unique_observations([row, dict(row, value="200")])
