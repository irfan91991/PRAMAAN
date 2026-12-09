import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from desk import paper, service, storage, workflow


class RecoveryTests(unittest.TestCase):
    def test_restart_after_fill_reuses_validated_result(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"DESK_DB": str(Path(tmp) / "db")}):
            storage.migrate()
            workspace = storage.session(None)
            run = storage.create(workspace, "fixture")
            save = storage.save

            def interrupted(record, status, stage, details=None):
                if stage == "finished":
                    raise RuntimeError("interrupted after paper accounting")
                return save(record, status, stage, details)

            with patch.object(storage, "save", side_effect=interrupted), self.assertRaises(RuntimeError):
                workflow.execute(workspace, run)
            before = paper.snapshot(workspace, run["id"])
            self.assertEqual(len(before["ledger"]), 1)
            with patch("research.engine.analyze", side_effect=AssertionError("repeated model work")):
                service.recover_interrupted_runs()
                service.recover_interrupted_runs()
            saved = storage.get(workspace, run["id"])
            self.assertEqual(saved["status"], "succeeded")
            self.assertEqual(saved["result"], run["result"])
            self.assertEqual(before, paper.snapshot(workspace, run["id"]))
            self.assertEqual([s["stage"] for s in saved["stages"]].count("resuming_validated_analysis"), 1)

    def test_unconfigured_readiness_has_no_external_calls(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(service.live_dependencies(),
                             {"model": "unconfigured", "market_reference": {"status": "unavailable"}})
