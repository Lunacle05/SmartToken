"""YJR: 8D coverage is measured and audited, not synthesized."""
import json
from pathlib import Path
import tempfile
import unittest
from syh.src.reference_model_pool import load_reference_model_pool
from yjr.src.model_catalog.coverage_audit import DIMENSIONS, audit_coverage, export_coverage

ROOT = Path(__file__).resolve().parents[2]

class EvidenceCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = load_reference_model_pool(ROOT / 'yjr/configs/models.json')

    def test_all_56_slots_and_separate_evidence_count(self):
        report = audit_coverage(self.models)
        summary = report['summary']
        self.assertEqual(summary['models'], 7)
        self.assertEqual(summary['total_slots'], 56)
        self.assertEqual(len(report['rows']), 56)
        self.assertEqual(summary['numeric_evidence_any_source'], 48)
        self.assertEqual(summary['same_protocol_independent_scores'], 16)
        self.assertEqual(summary['provider_native_quantified'], 34)
        self.assertEqual(summary['epoch_source_native_quantified'], 6)
        self.assertEqual(summary['epoch_nonoverlapping_newly_covered'], 6)
        self.assertIn('claude-haiku-4-5-20251001', summary['model_identity_review_required'])
        self.assertEqual(summary['historic_source_verified_scores'], 7)
        self.assertEqual(summary['not_yet_quantified_slots'], 8)
        self.assertEqual(summary['officially_unsupported_slots'], 1)
        self.assertEqual(summary['unquantified_non_unsupported_slots'], 7)
        self.assertFalse(summary['all_eight_dimensions_with_historic_quality_scores'])
        self.assertEqual(set(summary['by_dimension']), set(DIMENSIONS))
        self.assertEqual(summary['by_dimension']['multilingual']['any_numeric'], 4)
        self.assertTrue(all(not r['cross_protocol_scores_are_comparable'] for r in report['rows']))
        self.assertTrue(all(not r['is_absent_score_zero'] for r in report['rows']))

    def test_missing_not_fabricated_and_unsupported_not_zero(self):
        report = audit_coverage(self.models)
        def find(model, dim):
            return next(r for r in report['rows'] if r['model_id'] == model and r['dimension'] == dim)
        self.assertIsNone(find('deepseek-flash', 'math')['same_protocol_independent_score'])
        self.assertTrue(find('deepseek-flash', 'math')['numeric_evidence_available'])
        self.assertEqual(find('deepseek-flash', 'math')['epoch_source_native_metric_count'], 1)
        self.assertFalse(find('claude-haiku-4-5-20251001','math')['numeric_evidence_available'])
        self.assertTrue(find('claude-opus-5-5', 'math')['numeric_evidence_available'])
        self.assertIsNone(find('claude-opus-5-5', 'math')['historic_yjr_score'])
        self.assertFalse(find('claude-sonnet-5-5', 'reasoning')['historical_quality_threshold_met'])
        self.assertEqual(find('deepseek-v4-pro', 'multimodal')['coverage_tier'], 'unsupported')

    def test_roundtrip_export_with_source_integrity(self):
        before = (ROOT / 'yjr/configs/models.json').read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            report = export_coverage(self.models, folder)
            exported = json.loads((Path(folder) / 'YJR_7x8_evidence_coverage.json').read_text(encoding='utf-8'))
            self.assertEqual(exported, report)
            csv_bytes = (Path(folder) / 'YJR_7x8_evidence_coverage.csv').read_bytes()
            self.assertTrue(csv_bytes.startswith(b'\xef\xbb\xbf'))
            self.assertEqual(csv_bytes.count(b'\n'), 57)
        self.assertEqual((ROOT / 'yjr/configs/models.json').read_bytes(), before)

    def test_duplicate_model_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            audit_coverage([self.models[0], self.models[0]])
