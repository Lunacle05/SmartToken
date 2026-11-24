"""Launcher contracts; uses only the standard library and starts no service."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/run.py"


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT.is_file(), "Portable launcher has not been implemented")
        spec = importlib.util.spec_from_file_location("release_launcher", SCRIPT)
        self.launcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.launcher)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "relocated app"
        (self.root / "scripts").mkdir(parents=True)
        shutil.copyfile(SCRIPT, self.root / "scripts/run.py")

    def cli(self, *arguments, env=None):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SMARTTOKEN_", "SMARTSPACE_", "LLM_", "SYH_"))}
        clean.pop("PORT", None)
        clean.pop("HOST", None)
        clean.update(env or {})
        return subprocess.run(
            [sys.executable, "-I", "-S", str(self.root / "scripts/run.py"), *arguments],
            cwd=self.temp.name, env=clean, capture_output=True, text=True, timeout=10,
        )

    def test_config_works_after_relocation_without_dependencies_or_env_file(self):
        result = self.cli("config", "--env-file", str(self.root / "missing.env"))
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads(result.stdout)
        self.assertTrue(config["plan_only"])
        self.assertEqual(config["paths"]["SMARTTOKEN_LLC_ROOT"], str(self.root))
        self.assertEqual(config["paths"]["SMARTTOKEN_PLANNER_DIR"], str(self.root / "artifacts/planner-coverage-midpoint"))
        self.assertEqual(config["paths"]["SMARTTOKEN_OFFLINE_BUNDLE"], str(self.root / "syh/data/offline/bundle.json"))

    def test_env_parser_preserves_literals_quotes_hashes_and_environment_precedence(self):
        env_file = self.root / "config.env"
        env_file.write_text(
            '# comment\nSMARTSPACE_ACCESS_PASSWORD="space # literal" # comment\n'
            "SMARTTOKEN_API_KEY='$(echo do-not-run); `literal`'\n"
            'SMARTTOKEN_RECOMMENDATION_PORT=8322 # local\n'
            'SMARTTOKEN_ENCODER_PATH="custom encoder"\n'
            'SMARTTOKEN_NODE=C:\\Node\\node.exe\n'
            'SMARTTOKEN_PLANNER_DIR=custom-planner\n', encoding="utf-8")
        runtime = self.launcher.prepare_runtime(self.root, env_file, {"SMARTTOKEN_RECOMMENDATION_PORT": "8433"})
        env = runtime["env"]
        self.assertEqual(env["SMARTSPACE_ACCESS_PASSWORD"], "space # literal")
        self.assertEqual(env["SMARTTOKEN_API_KEY"], "$(echo do-not-run); `literal`")
        self.assertEqual(env["SMARTTOKEN_NODE"], "C:\\Node\\node.exe")
        self.assertEqual(env["SYH_RECOMMENDATION_SERVICE_URL"], "http://127.0.0.1:8433/api/v1/recommendations")
        self.assertEqual(env["SMARTTOKEN_ENCODER_PATH"], str(self.root / "custom encoder"))
        self.assertEqual(env["SMARTTOKEN_PLANNER_DIR"], str(self.root / "custom-planner"))

    def test_default_env_file_is_relative_to_launcher_root(self):
        (self.root / "config").mkdir()
        (self.root / "config/recommendation.env").write_text("PORT=6342\n", encoding="utf-8")
        result = self.cli("config")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["web_url"], "http://127.0.0.1:6342/")

    def test_api_dry_run_builds_local_factory_command_without_starting_it(self):
        result = self.cli("api", "--dry-run", env={"SMARTTOKEN_RECOMMENDATION_PORT": "8322"})
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual(plan["command"][1:], ["-m", "uvicorn", "syh.recommendation_factory:create_application", "--factory", "--host", "127.0.0.1", "--port", "8322"])
        self.assertEqual(plan["cwd"], str(self.root))

    def test_web_requires_password_before_launch(self):
        result = self.cli("web")
        self.assertEqual(result.returncode, 2)
        self.assertIn("SMARTSPACE_ACCESS_PASSWORD", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_web_dry_run_is_safe_without_password_and_never_discloses_credentials(self):
        result = self.cli("web", "--dry-run", env={"SMARTTOKEN_NODE": "custom-node"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["command"], ["custom-node", str(self.root / "llm/server/index.js")])
        result = self.cli("config", env={"SMARTSPACE_ACCESS_PASSWORD": "secret-password-927", "SMARTTOKEN_API_KEY": "secret-token-928"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("secret-password-927", result.stdout + result.stderr)
        self.assertNotIn("secret-token-928", result.stdout + result.stderr)

    def test_plan_only_loopback_and_offline_settings_cannot_be_disabled(self):
        runtime = self.launcher.prepare_runtime(self.root, self.root / "absent", {
            "PLAN_ONLY": "0", "SMARTTOKEN_PLAN_ONLY": "0", "HOST": "0.0.0.0", "HF_HUB_OFFLINE": "0",
            "TRANSFORMERS_OFFLINE": "0", "SMARTSPACE_ALLOW_UNAUTHENTICATED": "1",
            "LLM_MODEL": "should-not-load", "LLM_API_KEY": "secret",
            "SYH_RECOMMENDATION_SERVICE_URL": "https://remote.invalid/execute",
            "EXECUTION_START_SERVICE_URL": "https://remote.invalid/execute",
        })
        env = runtime["env"]
        self.assertEqual(env["PLAN_ONLY"], "1")
        self.assertEqual(env["SMARTTOKEN_PLAN_ONLY"], "1")
        self.assertEqual(env["HOST"], "127.0.0.1")
        self.assertEqual(env["HF_HUB_OFFLINE"], "1")
        self.assertEqual(env["TRANSFORMERS_OFFLINE"], "1")
        self.assertEqual(env["SYH_RECOMMENDATION_SERVICE_URL"], "http://127.0.0.1:8211/api/v1/recommendations")
        self.assertNotIn("SMARTSPACE_ALLOW_UNAUTHENTICATED", env)
        self.assertNotIn("LLM_MODEL", env)
        self.assertNotIn("LLM_API_KEY", env)
        self.assertNotIn("EXECUTION_START_SERVICE_URL", env)

    def test_bad_environment_inputs_fail_without_echoing_values(self):
        for contents in ("SMARTTOKEN_API_KEY='secret-unclosed", "PORT=secret-invalid-port", "SMARTTOKEN_RECOMMENDATION_PORT=0", "export SMARTTOKEN_API_KEY=secret-export"):
            with self.subTest(contents=contents):
                env_file = self.root / "bad.env"
                env_file.write_text(contents, encoding="utf-8")
                result = self.cli("config", "--env-file", str(env_file))
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("secret-", result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_env_file_cannot_inject_arbitrary_process_settings(self):
        env_file = self.root / "settings.env"
        env_file.write_text("PYTHONPATH=untrusted\nNODE_OPTIONS=--require=untrusted\nPLAN_ONLY=0\n", encoding="utf-8")
        runtime = self.launcher.prepare_runtime(self.root, env_file, {})
        self.assertNotIn("NODE_OPTIONS", runtime["env"])
        self.assertNotEqual(runtime["env"].get("PYTHONPATH"), "untrusted")
        self.assertEqual(runtime["env"]["PLAN_ONLY"], "1")


if __name__ == "__main__":
    unittest.main()
