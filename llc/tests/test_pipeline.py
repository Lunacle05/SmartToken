"""Contract tests use doubles; actual fitted-model checks are recorded separately."""
import copy
import tempfile
import unittest
from pathlib import Path

from pipeline import PredictionPipeline, render_tasks


def request(prompt="计算 100 增长到 120 的增长率"):
    return {"request_id": "test-001", "original_prompt": prompt}


def task(task_id, instruction, deps=()):
    return {"subtask_id": task_id, "instruction": instruction,
            "dimensions": ["math"], "dimension_confidence": {"math": .9},
            "depends_on": list(deps),
            "input_refs": ["original_prompt"] + [d + ".output" for d in deps],
            "output_type": "text"}


class Planner:
    def __init__(self, split=False, status="ok"):
        self.split, self.status = split, status

    def analyze(self, req):
        return {"plan": {"schema_version": "1.0", "request_id": req["request_id"],
                "direct_task": task("DIRECT", req["original_prompt"]),
                "subtasks": [task("T1", "计算增长率"), task("T2", "解释结果", ["T1"])] if self.split else []},
                "audit": {"status": self.status, "scores": {}, "reasons": []}}


class Predictor:
    model_ids = ["qwen3-8b", "gpt-5"]
    predictor_version = "model_aware_v3"

    def predict(self, text, model_ids=None, **kwargs):
        if "{{" in text:
            raise AssertionError("unresolved templates must never enter prediction")
        return {m: 12 for m in (self.model_ids if model_ids is None else model_ids)}


class PipelineTests(unittest.TestCase):
    def pipeline(self, split=False, status="ok"):
        return PredictionPipeline(Planner(split, status), Predictor())

    def test_direct_real_contract_returns_one_row_per_model(self):
        result = self.pipeline().predict(request())
        self.assertEqual(len(result["prediction_matrix"]["predictions"]), 2)
        self.assertEqual(result["status"], "ok")
        self.assertFalse(result["execution_performed"])
        self.assertTrue(result["ready_for_optimization"])

    def test_split_retains_direct_alternative_and_defers_missing_outputs(self):
        result = self.pipeline(True).predict(request())
        self.assertEqual({p["subtask_id"] for p in result["prediction_matrix"]["predictions"]}, {"DIRECT", "T1"})
        self.assertEqual(result["pending_predictions"][0]["subtask_id"], "T2")
        self.assertFalse(result["ready_for_optimization"])
        self.assertEqual(result["status"], "awaiting_context")

    def test_supplied_context_is_rendered_without_mutating_plan(self):
        pipeline = self.pipeline(True)
        source = pipeline.planner.analyze({"request_id": "test-001", "original_prompt": "输入"})["plan"]
        before = copy.deepcopy(source)
        rendered, pending = render_tasks(source, "输入", {"T1": "20%"})
        self.assertEqual(source, before)
        self.assertFalse(pending)
        self.assertIn("20%", next(t["prompt"] for t in rendered if t["subtask_id"] == "T2"))
        result = pipeline.repredict(pipeline.predict(request()), completed_outputs={"T1": "20%"})
        self.assertEqual(len(result["prediction_matrix"]["predictions"]), 6)

    def test_review_required_is_not_marked_ready(self):
        result = self.pipeline(status="needs_review").predict(request())
        self.assertEqual(result["status"], "needs_review")
        self.assertFalse(result["ready_for_optimization"])

    def test_invalid_models_and_context_are_rejected(self):
        for models in [["not-a-model"], [], ["qwen3-8b", "qwen3-8b"], "qwen3-8b"]:
            with self.subTest(models=models), self.assertRaises(ValueError):
                self.pipeline().predict(request(), model_ids=models)
        for outputs in [{"T9": "unknown"}, {"T1": 20}, {"T1": ""}]:
            with self.subTest(outputs=outputs), self.assertRaises(ValueError):
                self.pipeline(True).predict(request(), completed_outputs=outputs)

    def test_empty_prompt_is_rejected(self):
        with self.assertRaises(ValueError):
            self.pipeline().predict(request(" "))
        with self.assertRaisesRegex(ValueError, "MATERIAL_NOT_SUPPORTED"):
            self.pipeline().predict({**request(), "input_refs": [{"content": "do not drop"}]})

    def test_continuation_keeps_the_prior_plan_and_does_not_replan(self):
        pipeline = self.pipeline(True)
        first = pipeline.predict(request())
        def forbidden(_):
            raise AssertionError("a continuation must not replan")
        pipeline.planner.analyze = forbidden
        result = pipeline.repredict(first, completed_outputs={"T1": "20%"})
        self.assertEqual(first["task_plan"], result["task_plan"])
        self.assertEqual(len(result["prediction_matrix"]["predictions"]), 6)

    def test_control_dependencies_wait_without_leaking_unrequested_text(self):
        plan = self.pipeline(True).planner.analyze({"request_id":"test", "original_prompt":"input"})["plan"]
        plan["subtasks"][1]["input_refs"] = []
        rows, pending = render_tasks(plan, "input")
        self.assertEqual(pending[0]["subtask_id"], "T2")
        rows, pending = render_tasks(plan, "input", {"T1":"PRIVATE_NOT_REQUESTED"})
        self.assertFalse(pending)
        self.assertNotIn("PRIVATE_NOT_REQUESTED", next(r["prompt"] for r in rows if r["subtask_id"]=="T2"))


if __name__ == "__main__":
    unittest.main()
