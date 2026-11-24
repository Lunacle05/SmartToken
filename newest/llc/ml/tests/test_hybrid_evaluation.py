from __future__ import annotations
import importlib
import tempfile
import unittest
from pathlib import Path

from ml.tests.test_hybrid_planner import ModelDouble, request


def gold_record():
    return {"request_id": "test-request", "group_id": "test-only-group", "split": "test",
            "review_status": "approved", "review_source": "human", "reviewer": "synthetic-test-fixture",
            "label_policy_version": "0.5.1", "original_prompt": "解释光合作用",
            "direct_dimensions": ["knowledge"],
            "tasks": [{"task_id": "G1", "dimensions": ["knowledge"]}]}


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        try:
            self.module = importlib.import_module("ml.hybrid.evaluation")
        except ModuleNotFoundError:
            self.module = None
        self.assertIsNotNone(self.module, "evaluation and experiment harness are missing")

    def test_all_negative_predictions_do_not_receive_binary_macro_credit(self):
        result = self.module.multilabel_metrics([["coding"]] * 10, [[]] * 10)
        self.assertEqual(result["macro_f1"], 0.0)
        self.assertEqual(result["micro_f1"], 0.0)
        self.assertEqual(result["per_dimension"]["coding"]["fn"], 10)

    def test_real_per_label_and_exact_match_denominators(self):
        result = self.module.multilabel_metrics([["coding", "math"], ["math"]], [["coding"], ["math"]])
        self.assertAlmostEqual(result["micro_f1"], .8)
        self.assertEqual(result["exact_match"], .5)
        self.assertAlmostEqual(result["per_dimension"]["math"]["f1"], 2 / 3)

    def test_missing_dimensions_are_not_zero_gold(self):
        with self.assertRaises(ValueError):
            self.module.multilabel_metrics([None], [[]])

    def test_experiment_writes_four_mode_records_and_never_accepts_gold_inputs(self):
        from ml.hybrid.planner import HybridPlanner
        from ml.tests.test_hybrid_planner import ProviderDouble, proposal, task
        from ml.src.task_decomposer.schema import DIMENSIONS
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "run"
            raw = proposal([task("解释光合作用", ["解释光合作用"])])
            labels = {"predictions": [{"task_id": "DIRECT", "scores": {d: .8 if d == "knowledge" else .1 for d in DIMENSIONS}}]}
            planners = {"baseline": HybridPlanner(ModelDouble(), mode="baseline"),
                        "ml": HybridPlanner(ModelDouble(learned=True), mode="ml"),
                        "llm": HybridPlanner(None, ProviderDouble(raw, labels), mode="llm"),
                        "hybrid": HybridPlanner(ModelDouble())}
            manifest = self.module.run_experiment([request("解释光合作用")], planners, target)
            self.assertEqual(manifest["record_count"], 4)
            self.assertTrue((target / "results.jsonl").is_file())
            with self.assertRaises(ValueError):
                self.module.run_experiment([request("解释光合作用")], planners, target)
            with self.assertRaises(ValueError):
                self.module.run_experiment([{**request("解释光合作用"), "direct_dimensions": ["knowledge"]}], planners, Path(directory) / "leak")

    def test_missing_run_record_is_rejected_not_silently_dropped(self):
        with self.assertRaises(ValueError):
            self.module.score_results([], [gold_record()], expected_modes=["hybrid"])

    def test_failed_request_counts_against_coverage(self):
        results = [{"request_id": "test-request", "mode": "hybrid", "plan": None,
                    "audit": {"status": "failed", "llm_calls": []}}]
        scored = self.module.score_results(results, [gold_record()])
        self.assertEqual(scored["modes"]["hybrid"]["failure_count"], 1)
        self.assertIsNone(scored["modes"]["hybrid"]["request_label_metrics"])
        self.assertEqual(scored["modes"]["hybrid"]["failure_inclusive_exact_match"], 0)

    def test_subtask_metrics_require_explicit_human_alignment(self):
        from ml.hybrid.planner import HybridPlanner
        out = HybridPlanner(ModelDouble()).analyze(request("解释光合作用"))
        record = {"request_id": "test-request", "mode": "hybrid", **out}
        scored = self.module.score_results([record], [gold_record()])
        self.assertIsNone(scored["modes"]["hybrid"]["aligned_subtask_label_metrics"])
        alignment = {"request_id": "test-request", "mode": "hybrid", "gold_task_id": "G1",
                     "predicted_task_id": "DIRECT", "review_status": "approved",
                     "review_source": "human", "reviewer": "synthetic-test-fixture"}
        scored = self.module.score_results([record], [gold_record()], alignments=[alignment])
        self.assertEqual(scored["modes"]["hybrid"]["aligned_subtask_label_metrics"]["exact_match"], 1)

    def test_unknown_usage_is_not_reported_as_zero_total(self):
        from ml.hybrid.planner import HybridPlanner
        out = HybridPlanner(ModelDouble()).analyze(request("解释光合作用"))
        out["audit"]["llm_calls"] = [{"usage": {"input_tokens": 10, "output_tokens": None}}]
        scored = self.module.score_results([{"request_id": "test-request", "mode": "hybrid", **out}], [gold_record()])
        usage = scored["modes"]["hybrid"]["planning_usage"]
        self.assertEqual(usage["known_input_tokens"], 10)
        self.assertIsNone(usage["total_output_tokens"])

    def test_unreviewed_gold_is_rejected(self):
        gold = gold_record()
        gold["review_status"] = "pending"
        with self.assertRaises(ValueError):
            self.module.score_results([], [gold])

    def test_known_training_group_cannot_be_scored_as_held_out(self):
        from ml.hybrid.planner import HybridPlanner
        out = HybridPlanner(ModelDouble()).analyze(request("解释光合作用"))
        out["audit"]["model_metadata"] = {"data": {"splits": {"train": {"group_ids": ["test-only-group"]}}}}
        with self.assertRaisesRegex(ValueError, "overlap|leakage"):
            self.module.score_results([{"request_id": "test-request", "mode": "hybrid", **out}], [gold_record()])

    def test_missing_failed_request_latency_stays_unknown(self):
        result = self.module.score_results([{"request_id": "test-request", "mode": "hybrid", "plan": None,
                    "audit": {"status": "failed", "llm_calls": []}}], [gold_record()])
        self.assertIsNone(result["modes"]["hybrid"]["mean_planning_latency_ms"])

    def test_scoring_cannot_mix_annotation_policy_versions(self):
        from ml.hybrid.planner import HybridPlanner
        out = HybridPlanner(ModelDouble()).analyze(request("解释光合作用"))
        for gold_version, model_version in (("0.6.0", "0.5.1"), ("0.5.1", "0.4")):
            with self.subTest(gold_version=gold_version, model_version=model_version):
                gold = gold_record()
                gold["label_policy_version"] = gold_version
                out["audit"]["model_metadata"] = {"label_policy_version": model_version}
                with self.assertRaisesRegex(ValueError, "policy"):
                    self.module.score_results([{"request_id": "test-request", "mode": "hybrid", **out}], [gold])


if __name__ == "__main__":
    unittest.main()
