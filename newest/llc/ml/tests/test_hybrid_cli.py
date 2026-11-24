from __future__ import annotations
import importlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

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

    def test_offline_preflight_verifies_artifact_without_constructing_provider(self):
        artifact, encoder = Path("local-planner"), Path("local-encoder")
        loader = Mock(return_value=ModelDouble())
        models = SimpleNamespace(TaskModels=SimpleNamespace(load=loader))
        with patch.dict("sys.modules", {"ml.hybrid.models": models}), patch.dict("os.environ", {}, clear=True):
            with patch("ml.hybrid.llm.LLMClient.from_env", side_effect=AssertionError("offline must not construct provider")):
                with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
                    try:
                        code = self.cli.main(["preflight", "--offline", "--artifact", str(artifact),
                            "--encoder-path", str(encoder)])
                    except SystemExit:
                        self.fail("preflight must accept --offline and --encoder-path")
        self.assertEqual(code, 0)
        result = json.loads(out.getvalue())
        self.assertTrue(result["artifact_verified"])
        self.assertFalse(result["provider_configured"])
        self.assertFalse(result["provider_required"])
        loader.assert_called_once_with(artifact, encoder_path=encoder)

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

    def test_planning_commands_forward_relocated_encoder_to_model_loader(self):
        # Loading trusted weights is the expensive boundary; keep the real CLI
        # parser and planner, and exercise an actual analysis with its result.
        commands = [
            ["plan", "--input", "request.json"],
            ["run", "--inputs", "inputs.jsonl", "--outdir", "results"],
            ["serve"],
        ]
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "planner"
            encoder = Path(directory) / "relocated encoder"
            for command in commands:
                for mode in ("ml", "hybrid"):
                    with self.subTest(command=command[0], mode=mode):
                        loader = Mock(return_value=ModelDouble(learned=True))
                        models = SimpleNamespace(TaskModels=SimpleNamespace(load=loader),
                            FrozenModels=Mock(side_effect=AssertionError("must use supplied artifact")))
                        with redirect_stderr(io.StringIO()):
                            try:
                                args = self.cli.parser().parse_args(command + ["--artifact", str(artifact),
                                    "--encoder-path", str(encoder), "--offline"])
                            except SystemExit:
                                self.fail("planning command must accept --encoder-path")
                        with patch.dict("sys.modules", {"ml.hybrid.models": models}):
                            planner = self.cli.build_planner(args, mode)
                        loader.assert_called_once_with(artifact, encoder_path=encoder)
                        result = planner.analyze(request("解释光合作用"))
                        self.assertEqual(result["plan"]["direct_task"]["dimensions"], ["knowledge"])

    def test_preflight_passes_relocated_encoder_and_keeps_missing_artifact_error(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact = Path(directory) / "planner"
            encoder = Path(directory) / "relocated encoder"
            loader = Mock(return_value=ModelDouble())
            models = SimpleNamespace(TaskModels=SimpleNamespace(load=loader))
            arguments = ["preflight", "--artifact", str(artifact), "--encoder-path", str(encoder)]
            with patch.dict("sys.modules", {"ml.hybrid.models": models}), patch.dict("os.environ", {}, clear=True):
                with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
                    try:
                        code = self.cli.main(arguments)
                    except SystemExit:
                        self.fail("preflight must accept --encoder-path")
                self.assertTrue(json.loads(out.getvalue())["artifact_verified"])
                self.assertEqual(code, 2, "online preflight still requires provider configuration")
                loader.assert_called_once_with(artifact, encoder_path=encoder)
                loader.side_effect = ValueError("missing or malformed local model artifact")
                with redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(self.cli.main(arguments), 2)
                self.assertIn("missing or malformed", json.loads(err.getvalue())["detail"])

    def test_pure_llm_ignores_artifacts_and_encoder_paths(self):
        with redirect_stderr(io.StringIO()):
            try:
                args = self.cli.parser().parse_args(["plan", "--input", "request.json", "--mode", "llm",
                    "--artifact", "missing-planner", "--encoder-path", "missing-encoder"])
            except SystemExit:
                self.fail("LLM mode must accept an unused encoder override")
        env = {"HYBRID_LLM_API_URL": "http://127.0.0.1:11434/v1/chat/completions", "HYBRID_LLM_MODEL": "test-local"}
        # A blocked model import proves pure LLM construction needs no ML runtime.
        with patch.dict("sys.modules", {"ml.hybrid.models": None}), patch.dict("os.environ", env, clear=True):
            planner = self.cli.build_planner(args)
        self.assertEqual(planner.mode, "llm")
        self.assertIsNone(planner.models)
        self.assertIsNotNone(planner.llm)

    def test_legacy_build_arguments_without_encoder_override_still_work(self):
        args = SimpleNamespace(mode="ml", artifact=Path("existing-planner"), backend="v5",
            offline=True, uncertainty_margin=.08, max_llm_calls=2)
        loader = Mock(return_value=ModelDouble(learned=True))
        models = SimpleNamespace(TaskModels=SimpleNamespace(load=loader), FrozenModels=None)
        with patch.dict("sys.modules", {"ml.hybrid.models": models}):
            result = self.cli.build_planner(args).analyze(request("解释光合作用"))
        self.assertEqual(result["plan"]["direct_task"]["dimensions"], ["knowledge"])
        loader.assert_called_once_with(args.artifact)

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
