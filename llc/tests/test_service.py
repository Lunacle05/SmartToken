import unittest
from service import dispatch
from tests import test_pipeline as fixtures
from tests.test_pipeline import request


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.pipeline = fixtures.PipelineTests().pipeline()

    def test_bearer_auth_and_invalid_json(self):
        status, _ = dispatch("POST", "/predict", "", {}, self.pipeline, "test-key")
        self.assertEqual(status, 401)
        status, _ = dispatch("POST", "/predict", "Bearer test-key", [], self.pipeline, "test-key")
        self.assertEqual(status, 400)

    def test_native_predict_and_models(self):
        status, result = dispatch("POST", "/predict", "Bearer test-key", request(), self.pipeline, "test-key")
        self.assertEqual(status, 200)
        self.assertEqual(len(result["prediction_matrix"]["predictions"]), 2)
        status, result = dispatch("GET", "/models", "Bearer test-key", None, self.pipeline, "test-key")
        self.assertEqual(status, 200)
        self.assertTrue(all(m["callable"] is False for m in result["models"]))

    def test_frontend_plan_then_predictions(self):
        status, bundle = dispatch("POST", "/plans", "Bearer test-key",
                {"prompt_id": "p1", "original_prompt": "计算增长率"}, self.pipeline, "test-key")
        self.assertEqual(status, 200)
        status, result = dispatch("POST", "/token-predictions", "Bearer test-key",
                {"task_plans": bundle}, self.pipeline, "test-key")
        self.assertEqual(status, 200)
        self.assertEqual(result["prompt_id"], "p1")
        self.assertEqual(len(result["estimates"]), 2)

    def test_material_and_review_are_explicitly_blocked(self):
        status, result = dispatch("POST", "/plans", "Bearer test-key",
                {"prompt_id": "p1", "original_prompt": "计算", "input_refs": [{"content": "资料"}]}, self.pipeline, "test-key")
        self.assertEqual(status, 400)
        self.assertIn("MATERIAL_NOT_SUPPORTED", result["error"])
        status, _ = dispatch("POST", "/plans", "Bearer test-key",
                {"prompt_id": "p1", "original_prompt": "计算"}, fixtures.PipelineTests().pipeline(status="needs_review"), "test-key")
        self.assertEqual(status, 422)

    def test_imported_material_is_not_silently_dropped(self):
        _, bundle = dispatch("POST", "/plans", "Bearer test-key",
                {"prompt_id": "p1", "original_prompt": "计算增长率"}, self.pipeline, "test-key")
        bundle["plans"][0]["input_refs"] = [{"content":"must not silently disappear"}]
        status, _ = dispatch("POST", "/token-predictions", "Bearer test-key",
                {"task_plans": bundle}, self.pipeline, "test-key")
        self.assertEqual(status, 400)

    def test_repredict_continues_the_saved_native_plan(self):
        pipeline = fixtures.PipelineTests().pipeline(True)
        first = pipeline.predict(request())
        status, result = dispatch("POST", "/repredict", "Bearer test-key",
                {"previous_result":first, "completed_outputs":{"T1":"20%"}}, pipeline, "test-key")
        self.assertEqual(status, 200)
        self.assertEqual(first["task_plan"], result["task_plan"])
        self.assertEqual(len(result["prediction_matrix"]["predictions"]), 6)


if __name__ == "__main__":
    unittest.main()
