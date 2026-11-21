"""Command-level reproduction checks without ML/DL dependencies or downloads."""
import ast
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/reproduce.py"


class ReproductionCommandTests(unittest.TestCase):
    def test_child_interpreter_keeps_virtualenv_symlink_path(self):
        spec = importlib.util.spec_from_file_location("reproduction_driver", SCRIPT)
        driver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(driver)
        with tempfile.TemporaryDirectory() as folder:
            base_interpreter = Path(sys.executable)
            interpreter = Path(folder) / "venv" / "bin" / "python"
            interpreter.parent.mkdir(parents=True)
            try:
                interpreter.symlink_to(base_interpreter)
                resolution = contextlib.nullcontext()
            except OSError:
                # Windows may not grant symlink creation; emulate resolution of
                # this interpreter only, leaving all application paths real.
                real_resolve = Path.resolve

                def resolve(path, *args, **kwargs):
                    if path == interpreter:
                        return base_interpreter
                    return real_resolve(path, *args, **kwargs)

                resolution = patch.object(Path, "resolve", resolve)
            args = argparse.Namespace(step="verify", output_root=Path("outputs/reproduction"),
                                      data_dir=None, encoder_path=Path("artifacts/encoder"), labels=False)
            with resolution, patch.object(driver.sys, "executable", str(interpreter)):
                command = driver.build_command(args)
            self.assertEqual(command[0], str(interpreter))

    def command(self, step, *args, script=SCRIPT, cwd=None):
        result = subprocess.run([sys.executable, "-I", "-S", str(script), step, "--dry-run", *args],
                                cwd=cwd, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def option(self, command, name):
        return command[command.index(name) + 1]

    def test_default_dl_commands_use_no_labels_frozen_settings_and_local_encoder(self):
        train = self.command("train-dl")
        command = train["argv"]
        self.assertEqual(command[1:3], ["-m", "dl.train_v3"])
        self.assertIn("--no-label-features", command)
        for option, value in {"--epochs": "20", "--patience": "4", "--lr": "0.001",
                              "--hidden-dim": "128", "--raw-loss-weight": "0.2",
                              "--seed": "42", "--batch-size": "1024", "--device": "cpu"}.items():
            self.assertEqual(self.option(command, option), value)
        self.assertEqual(self.option(command, "--output-dir"), str(ROOT / "outputs/reproduction/no-labels"))
        self.assertEqual(self.option(command, "--encoder-path"), str(ROOT / "artifacts/encoder"))
        self.assertEqual(train["environment"], {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
        self.assertIn("--prepare-only", self.command("prepare-dl")["argv"])
        evaluation = self.command("evaluate-dl")["argv"]
        self.assertIn("--evaluate-only", evaluation)
        self.assertEqual(self.option(evaluation, "--output-dir"), str(ROOT / "outputs/reproduction/no-labels"))

    def test_labels_variant_and_overrides_are_anchored_to_relocated_app(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder) / "relocated app"
            script = app / "scripts/reproduce.py"
            script.parent.mkdir(parents=True)
            self.assertTrue(SCRIPT.is_file(), "Reproduction orchestrator must exist")
            shutil.copyfile(SCRIPT, script)
            result = self.command("train-dl", "--labels", "--device", "cuda", "--output-root", "runs/new",
                                  "--data-dir", "local data", "--encoder-path", "local encoder", script=script, cwd=folder)
            command = result["argv"]
            self.assertEqual(result["cwd"], str(app.resolve()))
            self.assertNotIn("--no-label-features", command)
            self.assertEqual(self.option(command, "--output-dir"), str(app / "runs/new/labels"))
            self.assertEqual(self.option(command, "--data-dir"), str(app / "local data"))
            self.assertEqual(self.option(command, "--cache-dir"), str(app / "runs/new/features"))
            self.assertEqual(self.option(command, "--encoder-path"), str(app / "local encoder"))
            self.assertFalse((app / "runs").exists(), "Dry-run must not create output directories")

    def test_ml_commands_use_shipped_reviewed_seed_and_frozen_coverage_base(self):
        train = self.command("train-ml")["argv"]
        self.assertEqual(self.option(train, "--data"), str(ROOT / "data/ml/reviewed_train_validation.jsonl"))
        self.assertEqual(self.option(train, "--outdir"), str(ROOT / "outputs/reproduction/planner-seed"))
        coverage = self.command("train-coverage")["argv"]
        self.assertEqual(self.option(coverage, "--base-artifact"), str(ROOT / "artifacts/planner"))
        self.assertEqual(self.option(coverage, "--dataset-dir"), str(ROOT / "data/ml/v051_320"))
        self.assertEqual(self.option(coverage, "--threshold-policy"), "equivalent-midpoint")
        self.assertIn("--acknowledge-ai-research", coverage)
        compare = self.command("evaluate-ml")["argv"]
        self.assertIn("compare-coverage", compare)
        self.assertEqual(self.option(compare, "--candidate-artifact"), str(ROOT / "artifacts/planner-coverage-midpoint"))
        self.assertEqual(self.option(compare, "--output"), str(ROOT / "outputs/reproduction/ml-validation.json"))

    def test_restore_and_calibration_use_selected_data_and_shipped_no_labels(self):
        restored = self.command("restore-data", "--output-root", "another run")["argv"]
        self.assertEqual(restored[1], str(ROOT / "scripts/restore_training_data.py"))
        self.assertEqual(self.option(restored, "--output-dir"), str(ROOT / "another run/data"))
        calibration = self.command("calibrate", "--data-dir", "custom records")["argv"]
        self.assertEqual(calibration[1:3], ["-m", "syh.calibrate_forecasts"])
        self.assertEqual(self.option(calibration, "--records"), str(ROOT / "custom records/records.parquet"))
        self.assertEqual(self.option(calibration, "--predictor-dir"), str(ROOT / "artifacts/token_predictor/no-labels"))
        self.assertEqual(self.option(calibration, "--llc-root"), str(ROOT))
        self.assertNotIn("--max-groups-per-split", calibration)

    def test_execution_runs_only_requested_step_offline_and_propagates_status(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder) / "app"
            script = app / "scripts/reproduce.py"
            script.parent.mkdir(parents=True)
            self.assertTrue(SCRIPT.is_file(), "Reproduction orchestrator must exist")
            shutil.copyfile(SCRIPT, script)
            (script.parent / "verify.py").write_text(
                "import json, os\nfrom pathlib import Path\n"
                "Path('observed.json').write_text(json.dumps({'cwd': str(Path.cwd()), 'offline': os.environ['HF_HUB_OFFLINE']}))\n"
                "raise SystemExit(7)\n", encoding="utf-8")
            result = subprocess.run([sys.executable, "-I", "-S", str(script), "verify"], cwd=folder,
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 7, result.stderr)
            observed = json.loads((app / "observed.json").read_text())
            self.assertEqual(observed, {"cwd": str(app), "offline": "1"})
            self.assertFalse((app / "outputs").exists())

    def test_help_needs_only_standard_library_and_no_step_means_no_execution(self):
        result = subprocess.run([sys.executable, "-I", "-S", str(SCRIPT), "--help"],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--dry-run", result.stdout)
        empty = subprocess.run([sys.executable, "-I", "-S", str(SCRIPT)], capture_output=True)
        self.assertNotEqual(empty.returncode, 0)


class LocalEncoderCliTests(unittest.TestCase):
    def functions(self, root=ROOT):
        """Exercise CLI function bodies without importing GPU training dependencies."""
        source = ROOT / "dl/train_v3.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        selected = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                    and node.name in {"_load_local_encoder", "main"}]
        self.assertEqual(len(selected), 2, "Explicit local encoder loading must exist")
        namespace = {"argparse": argparse, "Path": Path, "json": json,
                     "__file__": str(root / "dl/train_v3.py"), "__doc__": "test CLI",
                     "_device": lambda value: value}
        exec(compile(ast.Module(body=selected, type_ignores=[]), str(source), "exec"), namespace)
        return namespace

    def test_local_encoder_verifies_manifest_before_loading_and_never_fetches(self):
        spec = importlib.util.spec_from_file_location("scripts.download_encoder", ROOT / "scripts/download_encoder.py")
        validator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(validator)
        factory = Mock(return_value=object())
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            encoder = root / "local encoder"
            encoder.mkdir()
            content = b"frozen encoder fixture"
            (encoder / "model.bin").write_bytes(content)
            manifest = {"files": [{"path": "model.bin", "size": len(content), "sha256": hashlib.sha256(content).hexdigest()}]}
            (root / "artifacts").mkdir()
            (root / "artifacts/encoder-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            namespace = self.functions(root)
            package = types.ModuleType("scripts")
            package.__path__ = []
            sentence = types.ModuleType("sentence_transformers")
            sentence.SentenceTransformer = factory
            with patch.dict(sys.modules, {"scripts": package, "scripts.download_encoder": validator,
                                          "sentence_transformers": sentence}):
                model = namespace["_load_local_encoder"](encoder, "cpu")
                self.assertIs(model, factory.return_value)
                factory.assert_called_once_with(str(encoder.resolve()), local_files_only=True,
                                                trust_remote_code=False, device="cpu")
                factory.reset_mock()
                (encoder / "model.bin").write_bytes(b"corrupted")
                with self.assertRaises(ValueError):
                    namespace["_load_local_encoder"](encoder, "cpu")
                factory.assert_not_called()
                missing = root / "missing encoder"
                with self.assertRaises(ValueError):
                    namespace["_load_local_encoder"](missing, "cpu")
                self.assertFalse(missing.exists())

    def test_encoder_is_forwarded_to_prepare_train_and_evaluate_but_legacy_stays_lazy(self):
        for mode in ("--prepare-only", "--evaluate-only", None):
            with self.subTest(mode=mode):
                namespace = self.functions()
                encoder = object()
                namespace["_load_local_encoder"] = Mock(return_value=encoder)
                features = Mock(shape=(2, 8))
                features.__len__ = Mock(return_value=2)
                namespace["prepare_feature_cache"] = Mock(return_value=(features, [0, 1]))
                namespace["evaluate_saved_predictor"] = Mock(return_value={"overall": {}})
                namespace["train_predictor_v3"] = Mock(return_value={"overall": {}})
                argv = ["train_v3", "--data-dir", "data", "--cache-dir", "cache", "--output-dir", "output", "--encoder-path", "encoder"]
                if mode:
                    argv.append(mode)
                with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                    namespace["main"]()
                target = "prepare_feature_cache" if mode == "--prepare-only" else "evaluate_saved_predictor" if mode else "train_predictor_v3"
                self.assertIs(namespace[target].call_args.kwargs["encoder"], encoder)
                namespace["_load_local_encoder"].reset_mock()
                argv.remove("--encoder-path")
                argv.remove("encoder")
                with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                    namespace["main"]()
                namespace["_load_local_encoder"].assert_not_called()
                self.assertIsNone(namespace[target].call_args.kwargs.get("encoder"))


if __name__ == "__main__":
    unittest.main()
