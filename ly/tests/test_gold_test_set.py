"""Tests for the frozen independent gold set."""

from pathlib import Path
import json
import unittest

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
GOLD_PATH = PROJECT_ROOT / "ly/data/eval/gold_independent/gold_independent_v1.csv"
MANIFEST_PATH = PROJECT_ROOT / "ly/data/eval/gold_independent/manifest_v1.json"
LEAK_PATH = PROJECT_ROOT / "ly/data/eval/gold_independent/leak_check.json"


class GoldIndependentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gold = pd.read_csv(GOLD_PATH)
        with MANIFEST_PATH.open(encoding="utf-8") as handle:
            cls.manifest = json.load(handle)
        with LEAK_PATH.open(encoding="utf-8") as handle:
            cls.leak = json.load(handle)

    def test_gold_has_100_rows(self):
        self.assertEqual(len(self.gold), 100)

    def test_gold_excludes_train(self):
        self.assertFalse((self.gold["original_split"] == "train").any())

    def test_gold_is_unique(self):
        for column in ("review_id", "sample_id", "prompt"):
            self.assertFalse(self.gold[column].duplicated().any())

    def test_all_rows_are_gold_and_confirmed(self):
        self.assertTrue((self.gold["review_status"] == "gold").all())
        self.assertTrue((self.gold["review_decision"] == "confirm").all())

    def test_direct_and_split_are_consistent(self):
        direct = self.gold[self.gold["reviewer_should_split"] == 0]
        split = self.gold[self.gold["reviewer_should_split"] == 1]
        self.assertTrue((direct["reviewer_task_count"] == 1).all())
        self.assertTrue(split["reviewer_task_count"].isin([2, 3, 4]).all())

    def test_manifest_is_frozen(self):
        self.assertEqual(self.manifest["version"], "gold_independent_v1.0.0")
        self.assertEqual(self.manifest["review_status"], "gold")

    def test_leak_check_passes(self):
        self.assertEqual(self.leak["status"], "PASS")
        self.assertEqual(self.leak["forbidden_split_count"], 0)


if __name__ == "__main__":
    unittest.main()
