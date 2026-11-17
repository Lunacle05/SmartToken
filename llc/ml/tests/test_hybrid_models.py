"""Offline synthetic fixtures only; these tests do not measure project accuracy."""
from __future__ import annotations

import copy
import hashlib
import importlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


LABELS = (
    "agents", "coding", "reasoning", "knowledge", "math", "multilingual",
    "multimodal", "instruction_following",
)
WORDS = {
    "agents": "delegate tool workflow automation",
    "coding": "python programming function source code",
    "reasoning": "logical inference compare deduction",
    "knowledge": "historical facts encyclopedia information",
    "math": "calculate algebra equation arithmetic",
    "multilingual": "translate language french chinese",
    "multimodal": "image picture audio visual",
    "instruction_following": "strict format constraints exactly json",
}


def synthetic_records():
    records = []
    for split, repetitions in (("train", 3), ("validation", 2)):
        for label in LABELS:
            for repeat in range(repetitions):
                key = f"{split}-{label}-{repeat}"
                split_gold = repeat % 2 == 0
                boundary = {
                    "left": f"finish the first task independently {key}" if split_gold
                            else f"one related sentence because {key}",
                    "right": f"then begin a separate second task {key}" if split_gold
                             else f"the same explanation continues {key}",
                    "is_boundary": split_gold,
                }
                prompt = (
                    f"{WORDS[label]} {key} "
                    + ("first complete research then separately deliver a report" if split_gold
                       else "answer one simple question directly")
                    + " " + boundary["left"] + " " + boundary["right"]
                )
                dimensions = [label, "math"] if label == "coding" else [label]
                tasks = [{"instruction": f"{WORDS[label]} task {key}",
                          "context": f"source {key}", "dimensions": dimensions.copy()}]
                if split_gold:
                    tasks.append({"instruction": f"{WORDS[label]} result {key}",
                                  "context": "", "dimensions": dimensions.copy()})
                records.append({
                    "request_id": key, "group_id": f"group-{key}", "split": split,
                    "review_status": "approved", "review_source": "human",
                    "reviewer": "fixture-reviewer", "label_policy_version": "0.5.1",
                    "original_prompt": prompt, "should_split": split_gold,
                    "direct_dimensions": dimensions.copy(), "tasks": tasks,
                    "boundaries": [boundary],
                })
    return records


class HybridDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.data = importlib.import_module("ml.hybrid.data")
        except ModuleNotFoundError:
            cls.data = None

    def setUp(self):
        self.assertIsNotNone(self.data, "hybrid data validation module is not implemented")
        self.records = synthetic_records()

    def test_valid_records_are_copied_and_empty_labels_remain_empty(self):
        self.records[0]["direct_dimensions"] = []
        self.records[0]["tasks"][0]["dimensions"] = []
        result = self.data.validate_records(self.records)
        self.assertEqual(result[0]["direct_dimensions"], [])
        result[0]["tasks"][0]["dimensions"].append("coding")
        self.assertEqual(self.records[0]["tasks"][0]["dimensions"], [])

    def test_unreviewed_or_incomplete_gold_is_rejected(self):
        for field in ("review_status", "review_source", "reviewer", "direct_dimensions",
                      "should_split", "boundaries", "label_policy_version"):
            with self.subTest(field=field):
                records = copy.deepcopy(self.records)
                records[0].pop(field)
                with self.assertRaises(ValueError):
                    self.data.validate_records(records)
        self.records[0]["review_status"] = "candidate"
        with self.assertRaisesRegex(ValueError, "approved"):
            self.data.validate_records(self.records)

    def test_missing_task_labels_are_not_treated_as_all_zero(self):
        self.records[0]["tasks"][0].pop("dimensions")
        with self.assertRaisesRegex(ValueError, "dimensions"):
            self.data.validate_records(self.records)

    def test_approved_ai_generated_records_are_not_human_gold(self):
        for source in ("ai", "model", "synthetic-test-fixture", "Human"):
            with self.subTest(source=source):
                records = copy.deepcopy(self.records)
                records[0]["review_source"] = source
                with self.assertRaisesRegex(ValueError, "human"):
                    self.data.validate_records(records)

    def test_uniform_unsupported_policy_is_rejected(self):
        for record in self.records:
            record["label_policy_version"] = "0.6.0"
        with self.assertRaisesRegex(ValueError, "unsupported.*policy"):
            self.data.validate_records(self.records)

    def test_boundary_quotes_must_be_exact_and_in_source_order(self):
        for change in ("missing_left", "missing_right", "reversed", "changed_case"):
            with self.subTest(change=change):
                records = copy.deepcopy(self.records)
                boundary = records[0]["boundaries"][0]
                if change == "missing_left":
                    boundary["left"] = "invented left phrase"
                elif change == "missing_right":
                    boundary["right"] = "invented right phrase"
                elif change == "reversed":
                    boundary["left"], boundary["right"] = boundary["right"], boundary["left"]
                else:
                    boundary["left"] = boundary["left"].upper()
                with self.assertRaisesRegex(ValueError, "source.*order|ordered.*source"):
                    self.data.validate_records(records)

    def test_normalized_fingerprints_match_the_documented_encoding(self):
        self.assertTrue(hasattr(self.data, "normalized_prompt_sha256"), "normalized fingerprints are missing")
        self.assertEqual(self.data.normalize_text("  Ａ\tStraße \n"), "a strasse")
        self.assertEqual(self.data.normalized_prompt_sha256("  Ａ\tStraße \n"),
                         hashlib.sha256(b"a strasse").hexdigest())
        self.assertEqual(self.data.normalized_task_context_sha256(" Ａ\tStraße ", " ＣＯＮＴＥＸＴ "),
                         hashlib.sha256(b'["a strasse","context"]').hexdigest())

    def test_malformed_dimensions_and_gate_labels_are_rejected(self):
        for bad in (["unknown"], ["coding", "coding"], "coding", None):
            with self.subTest(bad=bad):
                records = copy.deepcopy(self.records)
                records[0]["direct_dimensions"] = bad
                with self.assertRaises(ValueError):
                    self.data.validate_records(records)
        self.records[0]["boundaries"][0]["is_boundary"] = 1
        with self.assertRaisesRegex(ValueError, "boolean"):
            self.data.validate_records(self.records)

    def test_test_records_require_explicit_validation_opt_in(self):
        self.records[-1]["split"] = "test"
        with self.assertRaisesRegex(ValueError, "test"):
            self.data.validate_records(self.records)
        self.assertEqual(self.data.validate_records(self.records, allow_test=True)[-1]["split"], "test")

    def test_request_ids_and_policies_must_be_consistent(self):
        self.records[1]["request_id"] = self.records[0]["request_id"]
        with self.assertRaisesRegex(ValueError, "request_id"):
            self.data.validate_records(self.records)
        self.records = synthetic_records()
        self.records[-1]["label_policy_version"] = "different-policy"
        with self.assertRaisesRegex(ValueError, "policy"):
            self.data.validate_records(self.records)

    def test_groups_cannot_cross_splits_but_can_repeat_within_train(self):
        self.records[1]["group_id"] = self.records[0]["group_id"]
        self.data.validate_records(self.records)
        self.records[-1]["group_id"] = self.records[0]["group_id"]
        with self.assertRaisesRegex(ValueError, "group.*split"):
            self.data.validate_records(self.records)

    def test_normalized_prompt_duplicates_cannot_cross_splits(self):
        self.records[-1]["original_prompt"] = "  " + self.records[0]["original_prompt"].upper().replace(" ", "\t") + "  "
        with self.assertRaisesRegex(ValueError, "prompt.*split"):
            self.data.validate_records(self.records)

    def test_normalized_task_context_duplicates_cannot_cross_splits(self):
        self.records[-1]["tasks"][0] = copy.deepcopy(self.records[0]["tasks"][0])
        self.records[-1]["tasks"][0]["instruction"] = self.records[-1]["tasks"][0]["instruction"].upper()
        with self.assertRaisesRegex(ValueError, "task.*split"):
            self.data.validate_records(self.records)

    def test_jsonl_errors_identify_the_line(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "records.jsonl"
            path.write_text(json.dumps(self.records[0]) + "\ninvalid json\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "line 2"):
                self.data.read_jsonl(path)


class HybridModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.models = importlib.import_module("ml.hybrid.models")
        except ModuleNotFoundError:
            cls.models = None

    def setUp(self):
        self.assertIsNotNone(self.models, "hybrid supervised models module is not implemented")

    def test_real_eight_head_training_roundtrip_and_calibrated_gates(self):
        with tempfile.TemporaryDirectory() as directory:
            metadata = self.models.train_models(synthetic_records(), directory)
            loaded = self.models.TaskModels.load(directory)
            scores = loaded.score_labels("python programming function source code")
            self.assertEqual(set(scores), set(LABELS))
            self.assertTrue(all(math.isfinite(v) and 0 <= v <= 1 for v in scores.values()))
            self.assertGreater(scores["coding"], scores["knowledge"])
            self.assertGreater(scores["coding"], 0.5)
            self.assertGreater(scores["math"], 0.5)
            self.assertGreater(sum(scores.values()), 1.1)
            self.assertEqual(set(loaded.thresholds), set(LABELS))
            for value in (*loaded.thresholds.values(), loaded.split_threshold, loaded.boundary_threshold):
                self.assertTrue(0 <= value <= 1)
            self.assertGreater(loaded.score_split("first complete research then separately deliver a report"),
                               loaded.score_split("answer one simple question directly"))
            self.assertGreater(loaded.score_boundary("finish the first task independently", "then begin a separate second task"),
                               loaded.score_boundary("one related sentence because", "the same explanation continues"))
            self.assertEqual(metadata, loaded.metadata)
            self.assertEqual(metadata["label_policy_version"], "0.5.1")
            self.assertEqual(metadata["calibration"]["coding"]["status"], "sigmoid_validation")
            self.assertEqual(metadata["calibration"]["split"]["status"], "sigmoid_validation")
            self.assertEqual(metadata["calibration"]["boundary"]["status"], "sigmoid_validation")
            self.assertEqual(metadata["features"]["type"], "char_tfidf")
            self.assertEqual(len(metadata["manifest_sha256"]), 64)
            self.assertEqual(len(metadata["model_sha256"]), 64)
            self.assertEqual(metadata["training"]["label_heads"], 8)
            self.assertEqual(metadata["data"]["splits"]["train"]["records"], 24)
            self.assertEqual(len(metadata["data"]["sources"]), 40)
            again = self.models.TaskModels.load(directory)
            self.assertEqual(scores, again.score_labels("python programming function source code"))

    def test_training_requires_positive_and_negative_support_for_every_head(self):
        records = synthetic_records()
        for record in records:
            record["direct_dimensions"] = ["coding"]
            for task in record["tasks"]:
                task["dimensions"] = ["coding"]
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "positive.*negative"):
                self.models.train_models(records, directory)
            self.assertFalse((Path(directory) / "models.joblib").exists())

    def test_persisted_source_fingerprints_support_independent_holdout_checks(self):
        records = synthetic_records()
        with tempfile.TemporaryDirectory() as directory:
            metadata = self.models.train_models(records, directory)
            source = metadata["data"]["sources"][0]
            self.assertIn("normalized_prompt_sha256", source)
            self.assertIn("normalized_task_context_sha256", source)
            self.assertEqual(source["normalized_prompt_sha256"],
                             hashlib.sha256(records[0]["original_prompt"].casefold().encode("utf-8")).hexdigest())
            self.assertEqual(len(source["normalized_task_context_sha256"]), 1 + len(records[0]["tasks"]))
            self.assertTrue(all(len(value) == 64 for value in source["normalized_task_context_sha256"]))
            loaded = self.models.TaskModels.load(directory)
            self.assertEqual(loaded.metadata["data"]["sources"][0], source)

    def test_training_requires_two_classes_for_split_and_boundary(self):
        for gate in ("split", "boundary"):
            with self.subTest(gate=gate), tempfile.TemporaryDirectory() as directory:
                records = synthetic_records()
                for record in records:
                    if record["split"] != "train":
                        continue
                    if gate == "split":
                        record["should_split"] = False
                        record["tasks"] = record["tasks"][:1]
                    else:
                        record["boundaries"][0]["is_boundary"] = False
                with self.assertRaisesRegex(ValueError, gate + ".*positive.*negative"):
                    self.models.train_models(records, directory)

    def test_test_records_never_enter_training(self):
        records = synthetic_records()
        records[-1]["split"] = "test"
        with tempfile.TemporaryDirectory() as directory, self.assertRaisesRegex(ValueError, "test"):
            self.models.train_models(records, directory)

    def test_missing_validation_support_is_explicit_and_never_fitted_on_train(self):
        records = [record for record in synthetic_records() if record["split"] == "train"]
        with tempfile.TemporaryDirectory() as directory:
            metadata = self.models.train_models(records, directory)
            loaded = self.models.TaskModels.load(directory)
            self.assertEqual(metadata["calibration"]["coding"]["status"], "unavailable_validation_classes")
            self.assertEqual(loaded.thresholds["coding"], 0.5)
            self.assertEqual(loaded.split_threshold, 0.5)

    def test_artifact_corruption_is_rejected_before_deserialization(self):
        with tempfile.TemporaryDirectory() as directory:
            self.models.train_models(synthetic_records(), directory)
            model_path = Path(directory) / "models.joblib"
            model_path.write_bytes(b"corrupt-not-a-pickle")
            with self.assertRaisesRegex(ValueError, "hash"):
                self.models.TaskModels.load(directory)

    def test_loading_an_artifact_with_an_unsupported_policy_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            self.models.train_models(synthetic_records(), directory)
            metadata_path = Path(directory) / "metadata.json"
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["label_policy_version"] = "0.6.0"
            metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            manifest_path = Path(directory) / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["files"]["metadata.json"] = hashlib.sha256(metadata_path.read_bytes()).hexdigest()
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "policy"):
                self.models.TaskModels.load(directory)

    def test_missing_encoder_path_does_not_trigger_download(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "local.*directory"):
                self.models.train_models(synthetic_records(), directory, encoder_path=Path(directory) / "missing")

    def test_import_and_frozen_adapter_construction_need_no_torch(self):
        result = subprocess.run([
            sys.executable, "-B", "-c",
            "import sys; from ml.hybrid.models import FrozenModels; "
            "adapter = FrozenModels(); assert 'torch' not in sys.modules; "
            "assert adapter.score_split('text') is None; "
            "assert adapter.score_boundary('left', 'right') is None",
        ], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_frozen_adapter_preserves_existing_input_pipeline_and_all_scores(self):
        seen = []
        class ExistingClassifier:
            thresholds = {label: 0.4 for label in LABELS}
            model_sha256 = "f" * 64
            preprocessing_version = "unchanged-test-input-pipeline"
            def predict_all_dimensions(self, text, context=""):
                seen.append((text, context))
                return {label: (index + 1) / 10 for index, label in enumerate(LABELS)}
        external = types.ModuleType("ml.src.task_decomposer.research_backends")
        external.build_classifier = lambda backend, **kwargs: ExistingClassifier()
        with patch.dict(sys.modules, {external.__name__: external}):
            adapter = self.models.FrozenModels()
            result = adapter.score_labels("untouched task", "necessary context")
            self.assertEqual(seen, [("untouched task", "necessary context")])
            self.assertEqual(len(result), 8)
            self.assertEqual(adapter.thresholds["coding"], 0.4)
            self.assertEqual(adapter.metadata["model_sha256"], "f" * 64)
            self.assertIsNone(adapter.score_split("text"))

    def test_frozen_v5_without_predict_all_uses_original_classifier_pipeline(self):
        import joblib
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from ml.src.task_decomposer.classifier import TaskClassifier

        texts = ["source context\nUSER:\npython code", "history context\nUSER:\nhistorical fact"]
        vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(2, 3)).fit(texts)
        estimator = LogisticRegression().fit(vectorizer.transform(texts), [1, 0])
        with tempfile.TemporaryDirectory() as directory:
            model_path = Path(directory) / "synthetic-frozen.joblib"
            joblib.dump({"label_cols": list(LABELS), "vectorizer": vectorizer,
                         "estimators": {label: estimator for label in LABELS},
                         "thresholds": {label: 0.0 for label in LABELS}}, model_path)
            original = TaskClassifier(model_path)
            external = types.ModuleType("ml.src.task_decomposer.research_backends")
            external.build_classifier = lambda backend, **kwargs: original
            with patch.dict(sys.modules, {external.__name__: external}):
                adapter = self.models.FrozenModels()
                scores = adapter.score_labels("python code", "source context")
                expected = original.classify("python code", "source context")["dimension_confidence"]
                self.assertEqual({label: round(value, 6) for label, value in scores.items()}, expected)
                self.assertNotEqual(scores, adapter.score_labels("python code", "history context"))


if __name__ == "__main__":
    unittest.main()
