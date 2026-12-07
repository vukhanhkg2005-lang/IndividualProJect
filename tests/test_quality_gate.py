import json
import unittest

from eval.intent_metrics import load_test, score
from eval.quality_gate import Check, evaluate_checks


class QualityGateTest(unittest.TestCase):
    def test_invalid_schema_and_duplicate_keys_get_no_credit(self):
        rows, _ = load_test()
        predictions = {row["id"]: json.dumps(row["target"]) for row in rows}
        valid = score(rows, predictions)
        self.assertEqual((valid["macro_f1"], valid["schema_rate"], valid["slot_em"]), (1, 1, 1))
        target = rows[0]
        key = target["id"]
        predictions[key] = predictions[key][:-1] + ', "soc": 16}'
        invalid = score(rows, predictions)
        self.assertIn(key, invalid["error_ids"])
        self.assertAlmostEqual(invalid["schema_rate"], 71 / 72)
        self.assertAlmostEqual(invalid["slot_em"], 71 / 72)
        self.assertLess(invalid["macro_f1"], 1)
        del predictions[key]
        with self.assertRaises(ValueError):
            score(rows, predictions)

    def test_missing_measurements_and_reduced_concurrency_fail(self):
        checks = evaluate_checks(None, {
            "completed": 0, "scenarios": 50, "audited_plans": 0, "unsafe_plans": 0,
            "decisions": 0, "consistent": 0, "driving_asks": 0, "concise": 0,
        }, {
            "requested": 60, "plan_n": 59, "replan_n": 0, "qa_n": 0, "errors": [],
            "plan_p95_ms": 1, "replan_p95_ms": None, "qa_p95_ms": None,
            "concurrent_n": 49, "concurrent_ok": 49, "incident_chain_n": 0, "incident_chain_ok": 0,
        }, graph_observed=False)
        self.assertEqual([check.name for check in checks if check.passed], ["Multi-step scenarios"])
        self.assertFalse(Check("minimum", .9399, ">=", .94, "n=72").passed)
        self.assertFalse(Check("maximum", 500.01, "<=", 500, "n=60").passed)
        self.assertFalse(Check("zero", .00001, "=", 0, "n=10000").passed)
