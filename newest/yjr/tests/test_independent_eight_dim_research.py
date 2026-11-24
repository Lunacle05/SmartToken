"""Source-level checks: eight slots, exact protocol, no fabricated scores."""
import json
import tempfile
import unittest
from pathlib import Path

from yjr.src.model_catalog.independent_evidence import (
    DIMENSIONS, PROTOCOL, load_independent_eight_dimension_evidence)
from syh.src.reference_model_pool import load_reference_model_pool
from yjr.src.model_catalog.planning_catalog import assess_planning_candidate

ROOT = Path(__file__).resolve().parents[2]


class IndependentResearchEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = load_reference_model_pool(ROOT / 'yjr/configs/models.json')
        cls.path = ROOT / 'yjr/data/catalog/livebench_v1_2026_06_25.json'
        cls.pin = ROOT / 'yjr/configs/independent_evidence_policy.json'

    def test_all_model_and_dimension_slots_exist_no_imputation(self):
        catalog = load_independent_eight_dimension_evidence(
            self.path, model_ids=[m['model_id'] for m in self.models], pin_file=self.pin)
        self.assertEqual(len(catalog), 7)
        self.assertTrue(all(set(row['dimensions']) == set(DIMENSIONS) for row in catalog.values()))
        self.assertEqual(sum(v is not None for row in catalog.values()
                             for v in row['dimensions'].values()), 16)
        self.assertIsNone(catalog['deepseek-flash']['dimensions']['math'])
        self.assertIsNone(catalog['claude-opus-5-5']['dimensions']['multilingual'])
        self.assertEqual(catalog['claude-opus-5-5']['dimensions']['math'], 97.1)
        self.assertEqual(catalog['deepseek-v4-pro']['dimensions']['instruction_following'], 67.7)

    def test_research_does_not_mutate_yjr_certified_historical_scores(self):
        opus = next(m for m in self.models if m['model_id'] == 'claude-opus-5-5')
        self.assertEqual(opus['quality_scores']['reasoning'], 52.0)
        self.assertIsNone(opus['quality_scores']['math'])
        self.assertEqual(opus['independent_dimension_evidence']['math'], 97.1)
        task = {'dimensions': ['math', 'instruction_following']}
        result = assess_planning_candidate(task, opus, 40, 80, 80)
        self.assertEqual(result['status'], 'provisional')
        self.assertIsNone(result['quality_score'])
        self.assertEqual(result['independent_benchmark_protocol'], PROTOCOL)
        self.assertTrue(result['independent_benchmark_complete'])
        self.assertAlmostEqual(result['independent_benchmark_mean'], (97.1 + 65.7) / 2)
        self.assertTrue(result['independent_benchmark_not_quality_guarantee'])

    def test_broken_pin_or_imputed_value_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            raw = self.path.read_text(encoding='utf-8')
            corrupted = raw.replace('97.1', '99.9', 1)
            (d / 'snapshot.json').write_text(corrupted, encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
                load_independent_eight_dimension_evidence(
                    d / 'snapshot.json', model_ids=[m['model_id'] for m in self.models], pin_file=self.pin)
            j = json.loads(raw)
            j['models']['deepseek-flash']['dimensions']['multilingual'] = 99
            (d / 'snapshot.json').write_text(json.dumps(j), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Unreviewed dimension'):
                load_independent_eight_dimension_evidence(
                    d / 'snapshot.json', model_ids=[m['model_id'] for m in self.models])


if __name__ == '__main__':
    unittest.main()
