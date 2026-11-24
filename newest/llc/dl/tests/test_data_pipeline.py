import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd


class CatalogTests(unittest.TestCase):
    def test_published_pools_have_fifty_distinct_models(self):
        from dl.catalog import XROUTE_GENERIC, build_catalog

        catalog = build_catalog(XROUTE_GENERIC)
        self.assertEqual(len(catalog), 50)
        self.assertEqual(sum(item["model_id"] == "gemma-2-9b-it" for item in catalog), 1)
        self.assertIn("gpt-5", {item["model_id"] for item in catalog})

    def test_case_collision_merges_but_version_suffix_does_not(self):
        from dl.catalog import build_catalog

        catalog = build_catalog(["gemma-2-9b-it", "deepseek-v3.1", "new-model"])
        ids = [item["model_id"] for item in catalog]
        self.assertEqual(len(ids), 35)
        self.assertEqual(ids.count("gemma-2-9b-it"), 1)
        self.assertIn("deepseek-v3.1", ids)
        self.assertIn("deepseek-v3.1-terminus", ids)
        self.assertIn("new-model", ids)


class NormalizationTests(unittest.TestCase):
    def test_xroute_excludes_names_outside_published_pool(self):
        from dl.data_pipeline import normalize_xroute_rows

        raw = pd.DataFrame([
            {"task_name": "math", "query": "Q", "model_name": name, "input_tokens": 5, "output_tokens": 6}
            for name in ("gemma-2-9b-it", "unpublished-model")
        ])
        self.assertEqual(normalize_xroute_rows(raw, "train")["model_id"].tolist(), ["gemma-2-9b-it"])

    def test_xroute_coverage_requires_all_published_models(self):
        from dl.catalog import XROUTE_GENERIC
        from dl.data_pipeline import validate_xroute_coverage

        validate_xroute_coverage(set(XROUTE_GENERIC))
        with self.assertRaisesRegex(ValueError, "missing published xRoute models"):
            validate_xroute_coverage({"gemma-2-9b-it"})

    def test_xroute_drops_invalid_usage_and_keeps_original_query(self):
        from dl.data_pipeline import normalize_xroute_rows

        raw = pd.DataFrame(
            [
                {"task_name": "math", "query": "  What is 2+2?  ", "model_name": "gemma-2-9b-it", "input_tokens": 9, "output_tokens": 4},
                {"task_name": "math", "query": "What is 2+2?", "model_name": "gemma-2-9b-it", "input_tokens": 9, "output_tokens": 0},
                {"task_name": "math", "query": "", "model_name": "gemma-2-9b-it", "input_tokens": 9, "output_tokens": 4},
            ]
        )
        rows = normalize_xroute_rows(raw, "train")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.iloc[0]["model_id"], "gemma-2-9b-it")
        self.assertEqual(rows.iloc[0]["original_query"], "What is 2+2?")
        self.assertEqual(rows.iloc[0]["output_tokens"], 4)

    def test_llmrouter_uses_completion_tokens_and_excludes_extras(self):
        from dl.data_pipeline import normalize_llmrouter_file

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "run.json"
            record = {"index": 1, "origin_query": "Q", "prompt": "Question: Q", "prompt_tokens": 12, "completion_tokens": 7, "cost": 0.01, "score": 1, "prediction": "A", "ground_truth": "A", "raw_output": "A"}
            path.write_text(json.dumps({"model_name": "Qwen3-8B", "dataset_name": "aime", "split": "test", "demo": False, "records": [record]}), encoding="utf-8")
            rows = normalize_llmrouter_file(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows.iloc[0]["model_id"], "qwen3-8b")
            self.assertEqual(rows.iloc[0]["output_tokens"], 7)
            self.assertEqual(rows.iloc[0]["prompt"], "Question: Q")
            path.write_text(json.dumps({"model_name": "openrouter", "dataset_name": "aime", "split": "test", "demo": False, "records": [record]}), encoding="utf-8")
            self.assertTrue(normalize_llmrouter_file(path).empty)

    def test_group_split_keeps_same_question_together_across_sources(self):
        from dl.data_pipeline import group_split

        rows = pd.DataFrame(
            [
                {"original_query": f"question {n}", "model_id": model, "source": source}
                for n in range(30)
                for model, source in (("qwen3-8b", "llmrouterbench"), ("gemma-2-9b-it", "xroutebench"))
            ]
        )
        assigned = group_split(rows, seed=42)
        self.assertEqual(set(assigned["split"]), {"train", "valid", "test"})
        self.assertTrue((assigned.groupby("original_query")["split"].nunique() == 1).all())
        self.assertEqual(assigned["split"].tolist(), group_split(rows, seed=42)["split"].tolist())


if __name__ == "__main__":
    unittest.main()
