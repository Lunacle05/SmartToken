"""Task label contract tests; predictor doubles avoid encoder downloads."""

import json
import io
import os
from contextlib import redirect_stderr
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


class LocalPredictor:
    model_ids = ["model-a", "model-b"]
    predictor_version = "fixture-v1"

    def __init__(self):
        self.calls = []

    def predict(self, text, model_ids=None):
        self.calls.append((text, model_ids))
        values = {"model-a": len(text), "model-b": len(text) + 10}
        return {name: values[name] for name in (self.model_ids if model_ids is None else model_ids)}


class LabelPredictor(LocalPredictor):
    predictor_version = "model_aware_v3"

    def predict(self, text, model_ids=None, *, dimensions=None, label_source=None, dimension_mask=None):
        self.calls.append((text, model_ids, dimensions, label_source, dimension_mask))
        value = 7 if dimensions is None else 11 + len(dimensions)
        return {name: value for name in model_ids}


def request(*tasks):
    return {"request_id": "r-1", "subtasks": list(tasks)}


def task(**changes):
    return {"subtask_id": "T1", "prompt": "Full text", "dimension": "coding", **changes}


class SubtaskTests(unittest.TestCase):
    def test_same_label_preserves_each_task_and_each_model_estimate(self):
        from dl.subtasks import SubtaskPredictor

        response = SubtaskPredictor(LocalPredictor()).predict(request(task(), task(subtask_id="T2", prompt="abc")))
        self.assertEqual(response, {
            "schema_version": "1.0", "request_id": "r-1", "predictor_version": "fixture-v1",
            "predictions": [
                {"subtask_id": "T1", "dimension": "coding", "model_id": "model-a", "output_tokens_est": 9},
                {"subtask_id": "T1", "dimension": "coding", "model_id": "model-b", "output_tokens_est": 19},
                {"subtask_id": "T2", "dimension": "coding", "model_id": "model-a", "output_tokens_est": 3},
                {"subtask_id": "T2", "dimension": "coding", "model_id": "model-b", "output_tokens_est": 13},
            ],
        })

    def test_selected_model_order_and_complete_prompt_are_preserved(self):
        from dl.subtasks import SubtaskPredictor

        predictor = LocalPredictor()
        response = SubtaskPredictor(predictor).predict(request(task(prompt="  abc\n")), ["model-b", "model-a"])
        self.assertEqual([row["output_tokens_est"] for row in response["predictions"]], [16, 6])
        self.assertEqual(predictor.calls, [("  abc\n", ["model-b", "model-a"])])

    def test_invalid_later_task_prevents_any_inference(self):
        from dl.subtasks import SubtaskPredictor

        invalid_rows = [
            task(subtask_id="T2", dimension=None),
            task(subtask_id="T2", dimension=["coding"]),
            {"subtask_id": "T2", "prompt": "x", "dimensions": "coding"},
            {"subtask_id": "T2", "prompt": "x", "dimensions": None},
            {"subtask_id": "T2", "prompt": "x", "dimensions": ["coding", "coding"]},
            {"subtask_id": "T2", "prompt": "x", "dimensions": ["coding", 7]},
            {"subtask_id": "T2", "prompt": "x", "dimensions": ["unknown"]},
            task(subtask_id="T2", dimension="unknown"),
            task(subtask_id="T2", dimensions=["math"]),
            task(subtask_id="T2", step_id="T3"),
            task(subtask_id="T2", prompt_template="another prompt"),
            task(subtask_id="T2", prompt=" "),
            task(subtask_id="T2", prompt="Summarize {{T1.output}}"),
            task(subtask_id="T2", rendered_prompt="Still {{T1.output}}"),
            task(),
            task(subtask_id=""),
            None,
        ]
        for invalid in invalid_rows:
            with self.subTest(invalid=invalid):
                predictor = LocalPredictor()
                with self.assertRaises(ValueError):
                    SubtaskPredictor(predictor).predict(request(task(), invalid))
                self.assertEqual(predictor.calls, [])

    def test_legacy_single_label_and_rendered_upstream_context(self):
        from dl.subtasks import SubtaskPredictor

        payload = request({"step_id": "T2", "prompt_template": "Explain {{T1.output}}",
                           "rendered_prompt": "Explain 42: the computed sales growth is 42%.", "dimensions": ["math"]})
        predictor = LocalPredictor()
        response = SubtaskPredictor(predictor).predict(payload, ["model-a"])
        self.assertEqual(response["predictions"], [{"subtask_id": "T2", "dimensions": ["math"], "model_id": "model-a", "output_tokens_est": 45}])
        self.assertEqual(predictor.calls[0][0], "Explain 42: the computed sales growth is 42%.")

    def test_native_ly_single_label_instruction_is_a_complete_prompt_alias(self):
        from dl.subtasks import SubtaskPredictor

        payload = request({"subtask_id": "T1", "instruction": "Compute 2+3.", "dimensions": ["math"],
                           "depends_on": [], "input_refs": ["original_prompt"]})
        response = SubtaskPredictor(LocalPredictor()).predict(payload, ["model-a"])
        self.assertEqual(response["predictions"], [{"subtask_id": "T1", "dimensions": ["math"], "model_id": "model-a", "output_tokens_est": 12}])

    def test_native_upstream_metadata_requires_rendered_context_before_any_inference(self):
        from dl.subtasks import SubtaskPredictor

        for metadata in [{"depends_on": ["T1"]}, {"input_refs": ["original_prompt", "T1.output"]}]:
            predictor = LocalPredictor()
            upstream = {"subtask_id": "T2", "instruction": "Explain the result.", "dimensions": ["knowledge"], **metadata}
            with self.subTest(metadata=metadata), self.assertRaisesRegex(ValueError, "rendered_prompt"):
                SubtaskPredictor(predictor).predict(request(task(), upstream))
            self.assertEqual(predictor.calls, [])
            upstream["rendered_prompt"] = "Explain the result 5 obtained by adding 2 and 3."
            response = SubtaskPredictor(predictor).predict(request(upstream), ["model-a"])
            self.assertEqual(response["predictions"][0]["dimensions"], ["knowledge"])
            self.assertEqual(predictor.calls[0][0], "Explain the result 5 obtained by adding 2 and 3.")

    def test_conflicting_native_instruction_and_prompt_is_rejected(self):
        from dl.subtasks import SubtaskPredictor

        predictor = LocalPredictor()
        with self.assertRaisesRegex(ValueError, "conflicting"):
            SubtaskPredictor(predictor).predict(request(task(instruction="different")))
        self.assertEqual(predictor.calls, [])

    def test_native_unsplit_direct_task_keeps_its_id_and_label(self):
        from dl.subtasks import SubtaskPredictor

        payload = {"request_id": "r-1", "subtasks": [], "direct_task": {
            "subtask_id": "DIRECT", "instruction": "Compute 2+3.", "dimensions": ["math"], "depends_on": [], "input_refs": ["original_prompt"]}}
        response = SubtaskPredictor(LocalPredictor()).predict(payload, ["model-a"])
        self.assertEqual(response["predictions"], [{"subtask_id": "DIRECT", "dimensions": ["math"], "model_id": "model-a", "output_tokens_est": 12}])

    def test_multilabel_tasks_are_not_split_or_counted_per_label(self):
        from dl.subtasks import SubtaskPredictor

        predictor = LocalPredictor()
        payload = request({"subtask_id": "T1", "prompt": "abc", "dimensions": ["math", "coding"], "label_source": "ml"})
        response = SubtaskPredictor(predictor).predict(payload)
        self.assertEqual(response["predictions"], [
            {"subtask_id": "T1", "dimensions": ["math", "coding"], "label_source": "ml", "model_id": "model-a", "output_tokens_est": 3},
            {"subtask_id": "T1", "dimensions": ["math", "coding"], "label_source": "ml", "model_id": "model-b", "output_tokens_est": 13},
        ])
        self.assertEqual(predictor.calls, [("abc", ["model-a", "model-b"])])

    def test_explicit_empty_and_missing_labels_have_distinct_output_metadata(self):
        from dl.subtasks import SubtaskPredictor

        response = SubtaskPredictor(LocalPredictor()).predict(request(
            {"subtask_id": "EMPTY", "prompt": "abc", "dimensions": []},
            {"subtask_id": "MISSING", "prompt": "abc"}), ["model-a"])
        self.assertEqual(response["predictions"], [
            {"subtask_id": "EMPTY", "dimensions": [], "model_id": "model-a", "output_tokens_est": 3},
            {"subtask_id": "MISSING", "dimensions": None, "label_source": "missing", "model_id": "model-a", "output_tokens_est": 3},
        ])

    def test_matching_scalar_and_array_preserve_array_shape_and_revalidation(self):
        from dl.subtasks import SubtaskPredictor, validate_request

        payload = request(task(dimensions=["coding"]))
        normalized = validate_request(payload)
        self.assertEqual(validate_request(normalized), normalized)
        response = SubtaskPredictor(LocalPredictor()).predict(normalized, ["model-a"])
        self.assertEqual(response["predictions"][0]["dimensions"], ["coding"])
        self.assertNotIn("dimension", response["predictions"][0])

    def test_v3_receives_each_rows_labels_and_provenance_with_rendered_text(self):
        from dl.subtasks import SubtaskPredictor

        predictor = LabelPredictor()
        response = SubtaskPredictor(predictor).predict(request(
            {"subtask_id": "T1", "prompt": "abc", "dimensions": ["coding", "math"], "label_source": "ml"},
            {"subtask_id": "T2", "instruction": "Use {{T1.output}}", "rendered_prompt": "Use abc", "dimensions": [], "label_source": "human"},
            {"subtask_id": "T3", "prompt": "abc"},
            task(subtask_id="T4", label_source="human")), ["model-b"])
        self.assertEqual(predictor.calls, [
            ("abc", ["model-b"], ["coding", "math"], "ml", None),
            ("Use abc", ["model-b"], [], "human", None),
            ("abc", ["model-b"], None, "missing", None),
            ("Full text", ["model-b"], ["coding"], "human", None),
        ])
        self.assertEqual([row["output_tokens_est"] for row in response["predictions"]], [13, 11, 7, 12])

    def test_dataset_proxy_mask_is_preserved_and_passed_to_v3(self):
        from dl.subtasks import SubtaskPredictor

        predictor = LabelPredictor()
        response = SubtaskPredictor(predictor).predict(request({"subtask_id": "T1", "prompt": "abc",
            "dimensions": ["math"], "label_source": "dataset_proxy", "dimension_mask": ["math", "coding"]}), ["model-a"])
        self.assertEqual(predictor.calls, [("abc", ["model-a"], ["math"], "dataset_proxy", ["math", "coding"])])
        self.assertEqual(response["predictions"], [{"subtask_id": "T1", "dimensions": ["math"],
            "label_source": "dataset_proxy", "dimension_mask": ["math", "coding"],
            "model_id": "model-a", "output_tokens_est": 12}])

    def test_invalid_partial_annotation_prevents_any_inference(self):
        from dl.subtasks import SubtaskPredictor

        invalid = [
            {"dimensions": ["math"], "label_source": "dataset_proxy"},
            {"dimensions": [], "label_source": "dataset_proxy", "dimension_mask": None},
            {"dimensions": ["math"], "label_source": "dataset_proxy", "dimension_mask": ["coding"]},
            {"dimensions": [], "label_source": "human", "dimension_mask": ["math", "math"]},
            {"dimensions": [], "label_source": "ml", "dimension_mask": ["unknown"]},
            {"dimensions": [], "label_source": "ml", "dimension_mask": "math"},
            {"dimensions": [], "label_source": "ml", "dimension_mask": [7]},
            {"dimensions": [], "label_source": "ml", "dimension_mask": None},
            {"dimension_mask": []},
        ]
        for fields in invalid:
            predictor = LabelPredictor()
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                SubtaskPredictor(predictor).predict(request(task(label_source="human"),
                    {"subtask_id": "T2", "prompt": "abc", **fields}))
            self.assertEqual(predictor.calls, [])

    def test_v3_invalid_later_provenance_prevents_all_inference(self):
        from dl.subtasks import SubtaskPredictor

        invalid = [
            {"dimensions": ["math"]}, {"dimensions": []},
            {"dimensions": ["math"], "label_source": "missing"},
            {"dimensions": [], "label_source": "unknown"},
            {"label_source": "human"}, {"label_source": None},
        ]
        for fields in invalid:
            predictor = LabelPredictor()
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, "label_source"):
                SubtaskPredictor(predictor).predict(request(task(label_source="human"),
                    {"subtask_id": "T2", "prompt": "abc", **fields}))
            self.assertEqual(predictor.calls, [])

    def test_v3_load_dispatches_separately_versioned_artifact(self):
        from dl.subtasks import SubtaskPredictor

        # Only model loading is replaced; dispatch, metadata and inference are real.
        predictor = LabelPredictor()
        loader = types.SimpleNamespace(load=lambda artifact_dir, **kwargs: predictor)
        module = types.ModuleType("dl.predictor_v3")
        module.TokenPredictorV3 = loader
        with tempfile.TemporaryDirectory() as tmp:
            artifact_dir = Path(tmp)
            (artifact_dir / "model_config.json").write_text(json.dumps({"architecture": "model_aware_v3"}), encoding="utf-8")
            with patch.dict(sys.modules, {"dl.predictor_v3": module}):
                adapter = SubtaskPredictor.load(artifact_dir)
            response = adapter.predict(request(task(label_source="human")), ["model-a"])
        self.assertEqual(response["predictor_version"], "model_aware_v3")
        self.assertEqual(response["predictions"][0]["output_tokens_est"], 12)

    def test_cli_rejects_missing_v3_provenance_before_loading_encoder(self):
        from dl.subtasks import SubtaskPredictor, main

        with tempfile.TemporaryDirectory() as tmp:
            artifact_dir = Path(tmp)
            tasks = artifact_dir / "tasks.json"
            tasks.write_text(json.dumps(request(task())), encoding="utf-8")
            (artifact_dir / "model_config.json").write_text(json.dumps({
                "architecture": "model_aware_v3", "model_ids": ["model-a"]}), encoding="utf-8")
            def unavailable_loader(*args, **kwargs):
                raise AssertionError("model loading must not start before provenance validation")
            with patch.object(SubtaskPredictor, "load", side_effect=unavailable_loader), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exit_info:
                    main(["--artifact-dir", str(artifact_dir), "--tasks", str(tasks)])
            self.assertEqual(exit_info.exception.code, 2)

    def test_invalid_request_and_model_selection_prevent_inference(self):
        from dl.subtasks import SubtaskPredictor

        for payload in [None, [], {}, request(), {"request_id": "", "subtasks": [task()]}, {"request_id": "r", "subtasks": {}}]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                SubtaskPredictor(LocalPredictor()).predict(payload)
        for model_ids in [["missing"], ["model-a", "missing"], ["model-a", "model-a"], [], "model-a"]:
            predictor = LocalPredictor()
            with self.subTest(model_ids=model_ids), self.assertRaises(ValueError):
                SubtaskPredictor(predictor).predict(request(task()), model_ids)
            self.assertEqual(predictor.calls, [])

    def test_invalid_predictor_values_are_not_reported_as_estimates(self):
        from dl.subtasks import SubtaskPredictor

        class MalformedPredictor(LocalPredictor):
            def predict(self, text, model_ids=None):
                return self.result

        for result in [{"model-a": 0}, {"model-a": -1}, {"model-a": 1.5}, {"model-a": True},
                       {"model-a": float("nan")}, {"model-a": float("inf")}, {}, {"model-b": 5}]:
            predictor = MalformedPredictor()
            predictor.result = result
            with self.subTest(result=result), self.assertRaises(ValueError):
                SubtaskPredictor(predictor).predict(request(task()), ["model-a"])

    def test_v1_artifact_reloads_and_drives_subtask_rows(self):
        from dl.features import FEATURE_STRATEGY, TEXT_LIMIT
        from dl.model import ModelAwareRegressor
        from dl.subtasks import SubtaskPredictor
        from dl.tests.test_model import FixedEncoder
        import torch

        with tempfile.TemporaryDirectory() as tmp:
            artifact_dir = Path(tmp)
            model = ModelAwareRegressor(4, 2, 8)
            with torch.no_grad():
                for parameter in model.parameters():
                    parameter.zero_()
            torch.save(model.state_dict(), artifact_dir / "model.pt")
            (artifact_dir / "model_config.json").write_text(json.dumps({
                "feature_strategy": FEATURE_STRATEGY, "text_limit": TEXT_LIMIT,
                "embedding_dim": 4, "model_ids": ["model-a", "model-b"], "hidden_dim": 8,
            }), encoding="utf-8")
            adapter = SubtaskPredictor.load(artifact_dir, encoder=FixedEncoder())
            response = adapter.predict(request(task()), ["model-b"])
            self.assertEqual(response["predictor_version"], "model_aware_v1")
            self.assertEqual(response["predictions"], [{"subtask_id": "T1", "dimension": "coding", "model_id": "model-b", "output_tokens_est": 1}])

    def test_v2_artifact_keeps_multilabel_metadata_without_label_conditioning(self):
        from dataclasses import asdict
        from dl.features_v2 import FeatureConfigV2, encode_prompt_features
        from dl.model import ModelAwareRegressor
        from dl.subtasks import SubtaskPredictor
        from dl.tests.test_features_v2 import WindowEncoder
        import torch

        config = FeatureConfigV2(window_tokens=20)
        features = encode_prompt_features(["abc"], WindowEncoder(), config=config)
        network = ModelAwareRegressor(features.shape[1], 1, hidden_dim=8)
        with torch.no_grad():
            for parameter in network.parameters():
                parameter.zero_()
        with tempfile.TemporaryDirectory() as tmp:
            artifact_dir = Path(tmp)
            torch.save(network.state_dict(), artifact_dir / "model.pt")
            (artifact_dir / "model_config.json").write_text(json.dumps({
                "architecture": "model_aware_v2", "feature_config": asdict(config),
                "embedding_dim": features.shape[1], "model_ids": ["model-a"], "hidden_dim": 8,
            }), encoding="utf-8")
            adapter = SubtaskPredictor.load(artifact_dir, encoder=WindowEncoder())
            response = adapter.predict(request(
                {"subtask_id": "T1", "prompt": "abc", "dimensions": ["coding", "math"]},
                {"subtask_id": "T2", "prompt": "abc", "dimensions": []},
                {"subtask_id": "T3", "prompt": "abc"}))
        self.assertEqual(response["predictor_version"], "model_aware_v2")
        self.assertEqual(response["predictions"], [
            {"subtask_id": "T1", "dimensions": ["coding", "math"], "model_id": "model-a", "output_tokens_est": 1},
            {"subtask_id": "T2", "dimensions": [], "model_id": "model-a", "output_tokens_est": 1},
            {"subtask_id": "T3", "dimensions": None, "label_source": "missing", "model_id": "model-a", "output_tokens_est": 1},
        ])

    def test_unsupported_architecture_fails_before_encoder_loading(self):
        from dl.subtasks import SubtaskPredictor

        with tempfile.TemporaryDirectory() as tmp:
            artifact_dir = Path(tmp)
            (artifact_dir / "model_config.json").write_text(json.dumps({"architecture": "future_unknown"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "architecture"):
                SubtaskPredictor.load(artifact_dir)

    def test_all_eight_labels_are_grouping_metadata_for_identical_prompt(self):
        from dl.subtasks import SubtaskPredictor

        labels = ["agents", "coding", "reasoning", "knowledge", "math", "multilingual", "multimodal", "instruction_following"]
        rows = [task(subtask_id=f"T{index}", dimension=dimension) for index, dimension in enumerate(labels)]
        response = SubtaskPredictor(LocalPredictor()).predict(request(*rows), ["model-a"])
        self.assertEqual([row["dimension"] for row in response["predictions"]], labels)
        self.assertEqual([row["output_tokens_est"] for row in response["predictions"]], [9] * 8)

    def test_cli_writes_selected_model_rows_to_json(self):
        from dl.subtasks import SubtaskPredictor, main

        with tempfile.TemporaryDirectory() as tmp:
            artifact_dir = Path(tmp)
            tasks, output = artifact_dir / "tasks.json", artifact_dir / "result.json"
            tasks.write_text(json.dumps(request(task())), encoding="utf-8")
            (artifact_dir / "model_config.json").write_text(json.dumps({"model_ids": ["model-a", "model-b"]}), encoding="utf-8")
            # Replace only encoder/model loading; exercise validation, prediction, and JSON IO.
            with patch.object(SubtaskPredictor, "load", return_value=SubtaskPredictor(LocalPredictor())):
                self.assertEqual(main(["--artifact-dir", str(artifact_dir), "--tasks", str(tasks), "--output", str(output), "--model-id", "model-b"]), 0)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["predictions"],
                             [{"subtask_id": "T1", "dimension": "coding", "model_id": "model-b", "output_tokens_est": 19}])

    def test_cli_rejects_unknown_model_before_loading_encoder(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact_dir = Path(tmp)
            tasks = artifact_dir / "tasks.json"
            tasks.write_text(json.dumps(request(task())), encoding="utf-8")
            (artifact_dir / "model_config.json").write_text(json.dumps({"model_ids": ["model-a"]}), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "dl.subtasks", "--artifact-dir", str(artifact_dir), "--tasks", str(tasks), "--model-id", "missing"],
                                    capture_output=True, text=True, cwd=Path(__file__).resolve().parents[2], env=os.environ.copy())
            self.assertEqual(result.returncode, 2)
            self.assertIn("unknown model", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_cli_validates_input_before_loading_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            tasks = Path(tmp) / "tasks.json"
            tasks.write_text(json.dumps(request(task(), task(subtask_id="T2", dimension="unknown"))), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "dl.subtasks", "--artifact-dir", str(Path(tmp) / "absent"), "--tasks", str(tasks)],
                                    capture_output=True, text=True, cwd=Path(__file__).resolve().parents[2], env=os.environ.copy())
            self.assertEqual(result.returncode, 2)
            self.assertIn("dimension", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
