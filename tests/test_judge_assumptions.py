"""Check selected economic assumptions, their provenance, and the compatibility path."""
from unittest import TestCase
from unittest.mock import Mock, patch

from research import engine
from sources import provider


class JudgeAssumptionsTests(TestCase):
    def analyze(self, choices, omit=False):
        model = Mock(name="controlled-model")
        model.name = "contract-test"
        model.log = []

        def select(stage, instruction, context, validate):
            if "evidence" in context:
                return validate({"choice": 0, "evidence_ids": [context["evidence"][0]["id"]]})
            if "choices" in context:
                return validate({"choice": 0})
            if "peers" in context:
                return validate({"peer": 0})
            answer = {"lead": 0, "objection": 1, "weights": [.55, .15, .30]}
            if not omit:
                answer["return_choices"] = choices
            return validate(answer)

        model.select.side_effect = select
        with patch("research.engine.Model", return_value=model):
            return engine.analyze(provider.collect("fixture"), "fixture", verify_fixture_model=True)

    def test_selected_returns_affect_downside_and_eligibility(self):
        standard = self.analyze(None, omit=True)
        revised = self.analyze([0, 0, 2])
        baseline = standard["forecast"]
        forecast = revised["forecast"]
        self.assertEqual(baseline["p_outperform"], forecast["p_outperform"])
        self.assertEqual(baseline["expected_downside"], .015)
        self.assertEqual(forecast["expected_downside"], .036)
        self.assertEqual(standard["risk"]["action"], "PROPOSE")
        self.assertEqual(revised["risk"]["action"], "NO_ACTION")
        self.assertEqual(baseline["event_id"], forecast["event_id"])
        self.assertNotEqual(baseline["revision_id"], forecast["revision_id"])
        self.assertFalse(forecast["performance_eligible"])
        roles = {a["argument_id"] for a in revised["analysts"]}
        self.assertEqual(roles, {a["argument_id"] for a in revised["judge"]["argument_assessments"]})
        for path in forecast["outcomes"]:
            self.assertEqual(len(path["argument_ids"]), 2)
            self.assertTrue(set(path["argument_ids"]) <= roles)
            self.assertIn("Judgmental", path["return_basis"])

    def test_unrecognized_choices_withhold_forecast(self):
        for choices in ([0, 2], [0, 0, 3], [True, 1, 1], [-1, 1, 1], "012", None):
            with self.subTest(choices=choices):
                result = self.analyze(choices)
                self.assertEqual(result["forecast"]["status"], "withheld")
                self.assertEqual(result["risk"]["action"], "NO_ACTION")
