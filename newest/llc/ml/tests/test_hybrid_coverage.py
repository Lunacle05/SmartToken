"""Synthetic contract checks only; these tests do not establish ML accuracy."""
from __future__ import annotations

import csv
import hashlib
import importlib
import io
import json
import pickle
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from ml.tests.test_hybrid_models import LABELS, WORDS, synthetic_records
from ml.tests.test_hybrid_planner import ModelDouble, request


def research_fixture(directory):
    directory.mkdir()
    counts = {}
    for split, repetitions in (("train", 3), ("validation", 2)):
        rows = []
        for label in LABELS:
            for index in range(repetitions):
                key = f"research-{split}-{label}-{index}"
                rows.append({"sample_id": key, "text": f"{WORDS[label]} {key}",
                             "context": "", "group_id": key, "source": "fixture-only",
                             **{d: int(d == label) for d in LABELS}, "none_reason": ""})
        with (directory / f"{split}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        counts[split.upper()] = len(rows)
    manifest = {"label_creator": "ChatGPT independent v0.5.1 annotation review; NOT human double-adjudicated Gold",
                "status": "READY_FOR_RESEARCH_TRAINING_NOT_INDEPENDENT_BLIND_BENCHMARK",
                "policy_sha256": "aebcea2a8b73c6404bd652d9ca2e556c43dfbafd4ed1b07081d6b292ad809a57",
                "counts": {**counts, "TEST": 1},
                "full_historical_pool_isolation": "UNVERIFIED"}
    (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (directory / "test_inputs.csv").write_text(
        "sample_id,text,context,group_id,source\nheldout-id,untouched heldout request,,heldout-group,fixture-only\n",
        encoding="utf-8")
    # A label loader must never inspect this private test file.
    (directory / "TEST_GOLD_PRIVATE").mkdir()
    (directory / "TEST_GOLD_PRIVATE/test_labels.csv").write_bytes(b"invalid private test bytes\xff")
    return directory


def edit_rows(path, change):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    change(rows)
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class CoverageDataTests(unittest.TestCase):
    def setUp(self):
        try:
            self.module = importlib.import_module("ml.hybrid.coverage")
        except ModuleNotFoundError:
            self.module = None
        self.assertIsNotNone(self.module, "research label-only training is not implemented")
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = research_fixture(Path(self.temporary.name) / "data")

    def test_loader_preserves_ai_provenance_and_never_opens_private_test(self):
        rows, provenance = self.module.load_research_rows(self.directory)
        self.assertEqual(len(rows), 40)
        self.assertEqual({r["split"] for r in rows}, {"train", "validation"})
        self.assertEqual({r["label_source"] for r in rows}, {"ai_research"})
        self.assertFalse(provenance["human_gold"])
        self.assertEqual(provenance["test_records_consumed"], 0)
        self.assertEqual(provenance["test_input_rows_audited"], 1)
        self.assertEqual(set(provenance["files"]), {"train.csv", "validation.csv", "manifest.json", "test_inputs.csv"})

    def test_explicit_test_rows_and_human_claims_are_rejected(self):
        for field, value in (("split", "test"), ("review_source", "human")):
            with self.subTest(field=field):
                path = self.directory / "train.csv"
                before = path.read_bytes()
                edit_rows(path, lambda rows: rows[0].update({field: value}))
                with self.assertRaisesRegex(ValueError, "split|provenance|human"):
                    self.module.load_research_rows(self.directory)
                path.write_bytes(before)

    def test_group_and_normalized_text_leakage_are_rejected(self):
        for field, value in (("group_id", "research-train-agents-0"),
                             ("text", "  DELEGATE TOOL WORKFLOW AUTOMATION research-train-agents-0  ")):
            with self.subTest(field=field):
                path = self.directory / "validation.csv"
                before = path.read_bytes()
                edit_rows(path, lambda rows: rows[0].update({field: value}))
                with self.assertRaisesRegex(ValueError, "leakage|overlap"):
                    self.module.load_research_rows(self.directory)
                path.write_bytes(before)

    def test_unlabelled_test_overlap_is_rejected_without_reading_gold(self):
        edit_rows(self.directory / "train.csv", lambda rows: rows[0].update(group_id="heldout-group"))
        with self.assertRaisesRegex(ValueError, "leakage|overlap"):
            self.module.load_research_rows(self.directory)

    def test_retained_base_sources_cannot_overlap_test_when_new_rows_are_disjoint(self):
        from ml.hybrid.data import normalized_prompt_sha256, normalized_task_context_sha256
        heldout = [{"sample_id": "TEST-1", "group_id": "test-group",
                    "text_sha256": normalized_prompt_sha256("Previously trained test prompt"),
                    "input_sha256": normalized_task_context_sha256("Previously trained test prompt", "")}]
        research = [{"sample_id": "NEW-TRAIN-1", "group_id": "new-group", "split": "train",
                     "text": "Different new research example", "context": ""}]
        base = {"data": {"sources": [{"request_id": "OLD-TRAIN-1", "group_id": "old-group", "split": "train",
            "normalized_prompt_sha256": normalized_prompt_sha256("Previously trained test prompt"),
            "normalized_task_context_sha256": [normalized_task_context_sha256("Previously trained test prompt", "")]}]}}
        with self.assertRaisesRegex(ValueError, "base.*test|test.*base"):
            self.module._check_external_partitions(research, base, heldout)

    def test_missing_or_nonbinary_labels_and_forged_manifest_fail(self):
        path = self.directory / "train.csv"
        before = path.read_bytes()
        for value in ("", "UNKNOWN", "2", "0.5"):
            edit_rows(path, lambda rows: rows[0].update(math=value))
            with self.assertRaisesRegex(ValueError, "label|binary"):
                self.module.load_research_rows(self.directory)
            path.write_bytes(before)
        manifest = json.loads((self.directory / "manifest.json").read_text())
        manifest["label_creator"] = "human-approved"
        (self.directory / "manifest.json").write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "provenance|human|AI"):
            self.module.load_research_rows(self.directory)


class CoverageTrainingTests(CoverageDataTests):
    def setUp(self):
        super().setUp()
        self.models = importlib.import_module("ml.hybrid.models")
        self.base = Path(self.temporary.name) / "base"
        self.models.train_models(synthetic_records(), self.base)
        self.output = Path(self.temporary.name) / "candidate"

    def train(self, **kwargs):
        kwargs.setdefault("reviewed_records", synthetic_records())
        return self.module.refit_label_heads(self.base, self.directory, self.output,
                                            acknowledge_ai_research=True, **kwargs)

    def test_candidate_preserves_gate_bytes_scores_and_immutable_source(self):
        before = {p.name: p.read_bytes() for p in self.base.iterdir()}
        original = self.models.TaskModels.load(self.base)
        gate_state = pickle.dumps((original._features, original._gates), protocol=4)
        metadata = self.train(reviewed_records=synthetic_records())
        candidate = self.models.TaskModels.load(self.output)
        self.assertEqual(gate_state, pickle.dumps((candidate._features, candidate._gates), protocol=4))
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.base.iterdir()})
        for text in ("one simple arithmetic answer", "first compute then explain", "计算中位数"):
            self.assertEqual(candidate.score_split(text), original.score_split(text))
            self.assertEqual(candidate.score_boundary(text, "then explain"), original.score_boundary(text, "then explain"))
        self.assertEqual(candidate.split_threshold, original.split_threshold)
        self.assertEqual(candidate.boundary_threshold, original.boundary_threshold)
        scores = candidate.score_labels("calculate algebra equation arithmetic")
        self.assertEqual(set(scores), set(LABELS))
        self.assertTrue(all(0 <= x <= 1 for x in scores.values()))
        self.assertGreater(scores["math"], scores["coding"])
        self.assertTrue(metadata["research_only"])
        self.assertFalse(metadata["coverage_training"]["human_gold"])
        self.assertEqual(metadata["coverage_training"]["test_records_consumed"], 0)
        self.assertEqual(metadata["coverage_training"]["base_model_sha256"], hashlib.sha256(before["models.joblib"]).hexdigest())
        self.assertEqual(metadata, candidate.metadata)

    def test_optional_midpoint_keeps_calibration_decisions_and_frozen_gates(self):
        import numpy as np
        self.train()
        original = self.models.TaskModels.load(self.output)
        midpoint_output = Path(self.temporary.name) / "candidate-midpoint"
        metadata = self.module.refit_label_heads(self.base, self.directory, midpoint_output,
            reviewed_records=synthetic_records(), acknowledge_ai_research=True,
            threshold_policy="equivalent-midpoint")
        midpoint = self.models.TaskModels.load(midpoint_output)
        self.assertEqual(original.metadata["coverage_training"]["threshold_policy"], "original")
        self.assertEqual(metadata["coverage_training"]["threshold_policy"], "equivalent-midpoint")
        self.assertEqual(pickle.dumps((original._features, original._gates), protocol=4),
                         pickle.dumps((midpoint._features, midpoint._gates), protocol=4))
        research, _ = self.module.load_research_rows(self.directory)
        reviewed, _ = self.module._reviewed_rows(synthetic_records())
        texts = [self.models._label_text(r["text"], r["context"])
                 for r in research + reviewed if r["split"] == "validation"]
        original_x = original._label_features.transform(texts)
        midpoint_x = midpoint._label_features.transform(texts)
        for label in LABELS:
            before = original._heads[label].scores(original_x)
            after = midpoint._heads[label].scores(midpoint_x)
            np.testing.assert_array_equal(before, after)
            np.testing.assert_array_equal(before >= original.thresholds[label], after >= midpoint.thresholds[label])
            self.assertTrue(metadata["calibration"][label]["threshold_placement"]["identical_validation_decisions"])
        with self.assertRaisesRegex(ValueError, "empty|exist"):
            self.module.refit_label_heads(self.base, self.directory, midpoint_output,
                reviewed_records=synthetic_records(), acknowledge_ai_research=True,
                threshold_policy="equivalent-midpoint")

    def test_training_requires_explicit_research_acknowledgement(self):
        with self.assertRaisesRegex(ValueError, "acknowledg"):
            self.module.refit_label_heads(self.base, self.directory, self.output)
        self.assertFalse(self.output.exists())

    def test_missing_raw_base_subtask_provenance_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "reviewed.*required|require.*reviewed"):
            self.train(reviewed_records=None)
        self.assertFalse(self.output.exists())

    def test_reviewed_records_must_cover_original_base_record_hashes(self):
        records = synthetic_records()
        records[0]["reviewer"] = "changed-attestation"
        with self.assertRaisesRegex(ValueError, "base.*record|record.*base"):
            self.train(reviewed_records=records)
        self.assertFalse(self.output.exists())

    def test_insufficient_validation_classes_fail_before_artifact_write(self):
        edit_rows(self.directory / "validation.csv", lambda rows: [r.update(math="0") for r in rows])
        records = synthetic_records()
        for record in records:
            if record["split"] == "validation":
                record["direct_dimensions"] = [d for d in record["direct_dimensions"] if d != "math"]
                for task in record["tasks"]:
                    task["dimensions"] = [d for d in task["dimensions"] if d != "math"]
        self.base = Path(self.temporary.name) / "base-without-validation-math"
        self.models.train_models(records, self.base)
        with self.assertRaisesRegex(ValueError, "validation.*math|math.*validation"):
            self.train(reviewed_records=records)
        self.assertFalse(self.output.exists())

    def test_reviewed_seed_overlap_and_test_seed_are_rejected(self):
        records = synthetic_records()
        records[0]["original_prompt"] = "delegate tool workflow automation research-validation-agents-0"
        records[0]["boundaries"] = []
        with self.assertRaisesRegex(ValueError, "leakage|overlap"):
            self.train(reviewed_records=records)
        records = synthetic_records()
        records[-1]["split"] = "test"
        with self.assertRaisesRegex(ValueError, "test"):
            self.train(reviewed_records=records)

    def test_source_output_cannot_be_overwritten(self):
        with self.assertRaisesRegex(ValueError, "empty|source|exist"):
            self.module.refit_label_heads(self.base, self.directory, self.base, acknowledge_ai_research=True)

    def test_candidate_scores_and_thresholds_fail_closed_on_invalid_numbers(self):
        self.train()
        import joblib
        bundle = joblib.load(self.output / "models.joblib")
        metadata = json.loads((self.output / "metadata.json").read_text())
        for value in (float("nan"), float("inf"), -.1, 1.1):
            metadata["thresholds"]["math"] = value
            with self.assertRaisesRegex(ValueError, "probability"):
                self.models.TaskModels(bundle, metadata)
        candidate = self.models.TaskModels.load(self.output)
        # Corrupt a real fitted label head; the public scoring path must reject it.
        candidate._heads["math"].calibrator = None
        candidate._heads["math"].estimator.coef_[:] = float("nan")
        with self.assertRaises(ValueError):
            candidate.score_labels("calculate an arithmetic answer")

    def test_missing_candidate_features_and_corrupt_asset_are_rejected(self):
        self.train()
        import joblib
        bundle = joblib.load(self.output / "models.joblib")
        metadata = json.loads((self.output / "metadata.json").read_text())
        bundle.pop("label_features")
        with self.assertRaisesRegex(ValueError, "label feature"):
            self.models.TaskModels(bundle, metadata)
        with (self.output / "models.joblib").open("ab") as stream:
            stream.write(b"corruption")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.models.TaskModels.load(self.output)

    def test_cli_creates_loadable_research_candidate(self):
        from ml.hybrid.cli import main
        reviewed = Path(self.temporary.name) / "reviewed.jsonl"
        reviewed.write_text("\n".join(json.dumps(r) for r in synthetic_records()), encoding="utf-8")
        with redirect_stdout(io.StringIO()) as stream:
            code = main(["train-coverage", "--base-artifact", str(self.base),
                         "--dataset-dir", str(self.directory), "--outdir", str(self.output),
                         "--reviewed-data", str(reviewed),
                         "--threshold-policy", "equivalent-midpoint",
                         "--acknowledge-ai-research"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(stream.getvalue())["research_only"])
        self.assertEqual(set(self.models.TaskModels.load(self.output).thresholds), set(LABELS))
        before = {p.name: p.read_bytes() for p in self.output.iterdir()}
        report_path = Path(self.temporary.name) / "comparison.json"
        code = main(["compare-coverage", "--base-artifact", str(self.base),
                     "--candidate-artifact", str(self.output), "--dataset-dir", str(self.directory),
                     "--reviewed-data", str(reviewed), "--output", str(report_path)])
        self.assertEqual(code, 0)
        report = json.loads(report_path.read_text())
        self.assertEqual(report["candidate"]["sample_count"], 16)
        self.assertEqual(report["candidate_threshold_policy"], "equivalent-midpoint")
        self.assertFalse(report["thresholds_changed"])
        self.assertFalse(report["test_labels_opened"])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.output.iterdir()})


class CoverageAuditTests(unittest.TestCase):
    def test_research_midpoint_uses_decision_gap_without_lowering_margin(self):
        from ml.hybrid import coverage
        self.assertTrue(hasattr(coverage, "_place_research_threshold"), "research threshold placement is missing")
        values = [.01, .6156673, .9636511, .9880409, .9881474, .9945846]
        chosen, audit = coverage._place_research_threshold(values, .9636511, "equivalent-midpoint")
        self.assertAlmostEqual(chosen, .7896592)
        self.assertEqual([v >= chosen for v in values], [False, False, True, True, True, True])
        self.assertTrue(all(abs(v - chosen) > .08 for v in values))
        self.assertEqual(audit["original_threshold"], .9636511)
        self.assertEqual(audit["largest_score_below_threshold"], .6156673)
        self.assertEqual(audit["smallest_score_at_or_above_threshold"], .9636511)
        original, audit = coverage._place_research_threshold(values, .9636511, "original")
        self.assertEqual(original, .9636511)

    def test_midpoint_retains_original_when_no_representable_two_sided_gap(self):
        from ml.hybrid import coverage
        self.assertTrue(hasattr(coverage, "_place_research_threshold"), "research threshold placement is missing")
        import math
        for values, threshold in (([.7, .9], .5), ([.1, .2], .5),
                                  ([.5, math.nextafter(.5, 1.)], math.nextafter(.5, 1.))):
            chosen, audit = coverage._place_research_threshold(values, threshold, "equivalent-midpoint")
            self.assertEqual(chosen, threshold)
            self.assertTrue(audit["identical_validation_decisions"])
        with self.assertRaisesRegex(ValueError, "policy"):
            coverage._place_research_threshold([.1, .9], .5, "unknown")
        with self.assertRaisesRegex(ValueError, "finite|probabilit"):
            coverage._place_research_threshold([float("nan"), .9], .5, "equivalent-midpoint")

    def test_uncertainty_reports_dimension_without_bypassing_review(self):
        from ml.hybrid.planner import HybridPlanner
        result = HybridPlanner(ModelDouble(uncertain=True), mode="ml").analyze(
            request("Explain the concept", allow_split=False))
        self.assertEqual(result["audit"]["status"], "needs_review")
        self.assertIn("uncertain_labels", result["audit"]["reasons"])
        details = result["audit"].get("uncertain_dimensions", {}).get("DIRECT", [])
        self.assertEqual(len(details), 1)
        self.assertEqual(details[0]["dimension"], "knowledge")
        self.assertEqual(details[0]["score"], .51)
        self.assertEqual(details[0]["threshold"], .5)
        self.assertAlmostEqual(details[0]["distance"], .01)
        self.assertEqual(details[0]["margin"], .08)

    def test_validation_report_measures_f1_abstention_and_threshold_gap(self):
        try:
            module = importlib.import_module("ml.hybrid.coverage_evaluation")
        except ModuleNotFoundError:
            module = None
        self.assertIsNotNone(module, "validation-only coverage comparison is missing")

        class Scorer:
            thresholds = {label: .5 for label in LABELS}

            def score_labels(self, text, context=""):
                self_outer.assertEqual(context, "actual context " + text)
                scores = {label: .01 for label in LABELS}
                scores["math"] = {"one": .9, "two": .52, "three": .1}[text]
                return scores

        self_outer = self
        rows = [{"sample_id": text, "text": text, "context": "actual context " + text,
                 "group_id": text, "source": "fixture", "split": "validation",
                 "label_source": "ai_research", "dimensions": ["math"] if text == "one" else []}
                for text in ("one", "two", "three")]
        report = module.evaluate_label_validation(Scorer(), rows)
        self.assertEqual(report["sample_count"], 3)
        self.assertEqual(report["uncertain_request_count"], 1)
        self.assertAlmostEqual(report["label_only_clear_rate"], 2 / 3)
        math = report["per_dimension"]["math"]
        self.assertEqual((math["tp"], math["fp"], math["fn"], math["tn"]), (1, 1, 0, 1))
        self.assertAlmostEqual(math["f1"], 2 / 3)
        self.assertEqual(math["uncertain_count"], 1)
        self.assertEqual(math["largest_score_below_threshold"], .1)
        self.assertEqual(math["smallest_score_at_or_above_threshold"], .52)
        self.assertAlmostEqual(math["decision_equivalent_gap_midpoint"], .31)
        self.assertEqual(report["rows"][1]["scores"]["math"], .52)
        rows[0]["split"] = "test"
        with self.assertRaisesRegex(ValueError, "validation"):
            module.evaluate_label_validation(Scorer(), rows)


if __name__ == "__main__":
    unittest.main()
