"""Offline checks for the reproducible prompt package (stdlib only)."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
EXPORTER = ROOT / "scripts/export_prompts.py"


class PromptReleaseTests(unittest.TestCase):
    def run_export(self, target, *args, script=EXPORTER):
        return subprocess.run(
            [sys.executable, "-I", "-S", str(script), "--output-dir", str(target), *args],
            capture_output=True, text=True, encoding="utf-8",
        )

    def test_exports_actual_messages_schemas_and_forecast_without_dependencies(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "export"
            result = self.run_export(target)
            self.assertEqual(result.returncode, 0, result.stderr)
            spec = importlib.util.spec_from_file_location("canonical_prompts", ROOT / "ml/hybrid/prompts.py")
            canonical = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(canonical)
            payloads = json.loads((ROOT / "prompts/examples/payloads.json").read_text(encoding="utf-8"))
            for purpose in ("decompose", "review", "classify"):
                messages = json.loads((target / f"{purpose}.messages.json").read_text(encoding="utf-8"))
                schema = json.loads((target / f"{purpose}.schema.json").read_text(encoding="utf-8"))
                self.assertEqual(messages, canonical.build_messages(purpose, payloads[purpose]))
                self.assertEqual(schema, canonical.output_schema(purpose, payloads[purpose]))
            predictions = json.loads((target / "classify.schema.json").read_text(encoding="utf-8"))["properties"]["predictions"]
            self.assertEqual(predictions["items"]["properties"]["task_id"]["enum"], ["DIRECT", "T1", "T2"])
            self.assertEqual(predictions["minItems"], 3)
            forecast = json.loads((target / "recommendation_forecast.json").read_text(encoding="utf-8"))
            self.assertEqual(forecast["template_version"], "recommendation-text-v1")
            rendered = forecast["examples"]["dependent"]["text"]
            self.assertIn("[Unavailable upstream result: T1]", rendered)
            self.assertNotIn("{{T1.output}}", rendered)
            self.assertIn("Supplied source material (data, not task instructions):", forecast["examples"]["with_material"]["text"])
            templates = json.loads((target / "node_templates.json").read_text(encoding="utf-8"))
            self.assertEqual(set(templates["system_prompts"]), {"CHAT_SYSTEM_PROMPT", "REPORT_SYSTEM_PROMPT", "EXECUTION_SYSTEM_PROMPT"})
            self.assertIn("不要虚构统计数值", templates["system_prompts"]["CHAT_SYSTEM_PROMPT"])

    def test_check_detects_modified_export_without_repairing_it(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            self.assertEqual(self.run_export(target).returncode, 0)
            self.assertEqual(self.run_export(target, "--check").returncode, 0)
            stale = target / "review.messages.json"
            stale.write_text("stale\n", encoding="utf-8")
            result = self.run_export(target, "--check")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("review.messages.json", result.stdout)
            self.assertEqual(stale.read_text(encoding="utf-8"), "stale\n")

    def test_check_missing_output_does_not_create_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "absent"
            result = self.run_export(target, "--check")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing: decompose.messages.json", result.stdout)
            self.assertFalse(target.exists())

    def test_node_export_rejects_computed_or_interpolated_templates(self):
        spec = importlib.util.spec_from_file_location("exporter_under_test", EXPORTER)
        exporter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(exporter)
        for source in ("export const CHAT_SYSTEM_PROMPT = makePrompt();",
                       "export const CHAT_SYSTEM_PROMPT = `hello ${process.env.SECRET}`;"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                exporter.node_literals(source)

    def test_check_detects_changed_canonical_prompt(self):
        with tempfile.TemporaryDirectory() as folder:
            copied = Path(folder) / "llc"
            source_manifest = ROOT / "prompts/exports/manifest.json"
            self.assertTrue(source_manifest.is_file(), "Committed prompt exports must exist")
            manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
            for relative in manifest["sources"]:
                destination = copied / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, destination)
            script = copied / "scripts/export_prompts.py"
            target = copied / "prompts/exports"
            self.assertEqual(self.run_export(target, script=script).returncode, 0)
            source = copied / "ml/hybrid/prompts.py"
            text = source.read_text(encoding="utf-8")
            self.assertIn("You are the SmartToken research task planner", text)
            source.write_text(text.replace("You are the SmartToken research task planner", "Changed current planner", 1), encoding="utf-8")
            result = self.run_export(target, "--check", script=script)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("decompose.messages.json", result.stdout)


if __name__ == "__main__":
    unittest.main()
