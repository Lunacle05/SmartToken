from __future__ import annotations
import importlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from ml.tests.test_hybrid_planner import ModelDouble, request


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        try:
            self.cli = importlib.import_module("ml.hybrid.cli")
            self.service = importlib.import_module("ml.hybrid.service")
        except ModuleNotFoundError:
            self.cli = self.service = None
        self.assertIsNotNone(self.cli, "CLI/service not implemented")

    def test_help_exits_without_loading_models(self):
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as exc:
            self.cli.main(["--help"])
        self.assertEqual(exc.exception.code, 0)

    def test_preflight_reports_missing_configuration_without_provider_call(self):
        with patch.dict("os.environ", {}, clear=True), redirect_stdout(io.StringIO()) as out:
            code = self.cli.main(["preflight"])
        result = json.loads(out.getvalue())
        self.assertFalse(result["real_inference_tested"])
        self.assertFalse(result["provider_configured"])
        self.assertNotEqual(code, 0)

    def test_plan_command_writes_actual_planner_output(self):
        from ml.hybrid.planner import HybridPlanner
        with tempfile.TemporaryDirectory() as directory:
            source, target = Path(directory) / "request.json", Path(directory) / "result.json"
            source.write_text(json.dumps(request("解释光合作用")), encoding="utf-8")
            with patch.object(self.cli, "build_planner", return_value=HybridPlanner(ModelDouble())):
                code = self.cli.main(["plan", "--input", str(source), "--output", str(target), "--offline"])
            result = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(code, 0)
            self.assertEqual(result["plan"]["direct_task"]["dimensions"], ["knowledge"])

    def test_service_auth_is_required(self):
        from ml.hybrid.planner import HybridPlanner
        status, data = self.service.dispatch("POST", "/task-plan", "", b"{}", HybridPlanner(ModelDouble()), "test-secret")
        self.assertEqual(status, 401)
        self.assertNotIn("test-secret", json.dumps(data))

    def test_service_preserves_native_contract_and_rejects_invalid_requests(self):
        from ml.hybrid.planner import HybridPlanner
        planner = HybridPlanner(ModelDouble())
        status, data = self.service.dispatch("POST", "/task-plan", "Bearer test-secret",
            json.dumps(request("解释光合作用")).encode(), planner, "test-secret")
        self.assertEqual(status, 200)
        self.assertEqual(set(data), {"schema_version", "request_id", "subtasks", "direct_task"})
        status, _ = self.service.dispatch("POST", "/task-plan", "Bearer test-secret", b"{}", planner, "test-secret")
        self.assertEqual(status, 400)

    def test_service_blocks_review_required_plan_from_execution_endpoint(self):
        from ml.hybrid.planner import HybridPlanner
        planner = HybridPlanner(ModelDouble())
        body = json.dumps(request("分析数据，写出结论")).encode()
        status, data = self.service.dispatch("POST", "/task-plan", "Bearer test-secret", body, planner, "test-secret")
        self.assertEqual(status, 422)
        self.assertEqual(data["error"], "REVIEW_REQUIRED")
        status, data = self.service.dispatch("POST", "/analyze", "Bearer test-secret", body, planner, "test-secret")
        self.assertEqual(status, 200)
        self.assertEqual(data["audit"]["status"], "needs_review")

    def test_service_refuses_oversized_body(self):
        from ml.hybrid.planner import HybridPlanner
        status, _ = self.service.dispatch("POST", "/analyze", "Bearer test-secret", b" " * 262145,
                                         HybridPlanner(ModelDouble()), "test-secret")
        self.assertEqual(status, 413)

    def test_score_rejects_result_tampering_before_loading_gold(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / "manifest.json").write_text(json.dumps({"status": "complete", "modes": ["hybrid"],
                                                           "results_sha256": "0" * 64}), encoding="utf-8")
            (run / "results.jsonl").write_text("{}\n", encoding="utf-8")
            with redirect_stderr(io.StringIO()) as err:
                code = self.cli.main(["score", "--run-dir", str(run), "--gold", str(run / "absent-gold.jsonl")])
            self.assertEqual(code, 2)
            self.assertIn("hash", json.loads(err.getvalue())["detail"])


if __name__ == "__main__":
    unittest.main()
