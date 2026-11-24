"""Tests use the captured real catalog; corruption checks never become catalog data."""
import json
from pathlib import Path
import tempfile
import unittest
import shutil
from decimal import Decimal
from yjr.src.model_catalog.real_catalog import RealCatalog, ROOT, filter_candidates
from yjr.src.model_catalog.lmspeed import extract
from syh.src.contracts import ContractError, validate_models


class RealCatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = RealCatalog()
        self.plan = json.loads((ROOT/'data/catalog/TaskPlan.user_request.json').read_text(encoding='utf-8'))

    def test_real_models_frozen_shape_and_unverified_state(self):
        validate_models(self.catalog.models)
        expected = set(json.loads((ROOT/'fixtures/models.mock.json').read_text(encoding='utf-8'))[0])
        self.assertEqual(len(self.catalog.models), 7)
        for model in self.catalog.models:
            self.assertEqual(set(model), expected)
            self.assertNotEqual(model['provider'], 'mock')
            self.assertNotIn('demo-model', model['model_id'])
            self.assertFalse(model['callable'])
            self.assertEqual(self.catalog.sources[model['model_id']]['availability']['status'], 'unverified')

    def test_online_matrix_uses_real_models_and_actual_user_request(self):
        matrix = filter_candidates(self.plan)
        from yjr.src.model_catalog.catalog import filter_candidates as default_filter
        self.assertEqual(matrix, default_filter(self.plan))
        self.assertEqual(set(matrix), {'schema_version', 'request_id', 'eligible_models', 'rejected'})
        self.assertEqual(matrix['eligible_models'], {'DIRECT': []})
        self.assertEqual(len(matrix['rejected']), 7)
        self.assertEqual({r['reason_code'] for r in matrix['rejected']}, {'UNAVAILABLE'})
        self.assertEqual({r['model_id'] for r in matrix['rejected']}, {m['model_id'] for m in self.catalog.models})

    def test_real_observation_transformation_and_estimate_gate(self):
        snapshots = json.loads((ROOT/'data/catalog/lmspeed.snapshot.json').read_text(encoding='utf-8'))
        for snapshot in snapshots:
            for model in self.catalog.models:
                observation = snapshot['records'].get(self.catalog.sources[model['model_id']]['benchmark_slug'])
                score = model['quality_scores'][snapshot['dimension']]
                if observation and observation['rating'] == '正式评级' and observation['score'] is not None:
                    self.assertAlmostEqual(score, max(0, float(Decimal(str(observation['score']))-Decimal(str(observation['uncertainty_80'])))))
                else:
                    self.assertIsNone(score)

    def test_prices_match_captured_official_rate_cards(self):
        models = {m['model_id']: m for m in self.catalog.models}
        self.assertEqual(models['claude-sonnet-5-5']['pricing'], dict(input_usd_per_1m=2.0, output_usd_per_1m=10.0))
        self.assertEqual(models['deepseek-flash']['pricing'], dict(input_usd_per_1m=.30, output_usd_per_1m=1.20))
        self.assertEqual(self.catalog.sources['claude-haiku-5-5']['pricing']['tiers'][0]['input'], .10)
        self.assertFalse(self.catalog.sources['deepseek-flash']['pricing']['exact_for_all_requests'])

    def test_offline_audit_is_separate_and_never_enables_execution(self):
        before = json.dumps(self.catalog.models, sort_keys=True)
        report = self.catalog.offline_quality_report(self.plan)
        self.assertTrue(report['not_for_execution'])
        self.assertNotIn('eligible_models', report)
        self.assertEqual(before, json.dumps(self.catalog.models, sort_keys=True))
        self.assertTrue(all(any('QUALITY_UNKNOWN' in reason for reason in r['reasons']) for r in report['excluded']))

    def test_theoretical_matrix_keeps_unknown_separate_from_below_threshold(self):
        matrix = self.catalog.theoretical_candidate_matrix(self.plan)
        # Compare the current routing policy with its separately pinned *derived* fixture.
        # The original historical matrix is retained for provenance and must not
        # overwrite current rules for instruction_following.
        current = json.loads((ROOT/'data/catalog/CandidateMatrix.theoretical.current_policy.json').read_text(encoding='utf-8'))
        self.assertEqual(matrix, current)
        historic = json.loads((ROOT/'data/catalog/CandidateMatrix.theoretical.json').read_text(encoding='utf-8'))
        for task_id, task_row in matrix['tasks'].items():
            for current_row, old_row in zip(task_row['models'], historic['tasks'][task_id]['models']):
                self.assertEqual(current_row['model_id'], old_row['model_id'])
                self.assertEqual(current_row['quality_scores'], old_row['quality_scores'])
                self.assertEqual(current_row['exclusion_reasons'], old_row['exclusion_reasons'])
                expected_pending = [r for r in old_row['pending_reasons']
                                    if r != 'instruction_following:QUALITY_UNKNOWN']
                self.assertEqual(current_row['pending_reasons'], expected_pending)
        self.assertEqual(matrix['request_id'], self.plan['request_id'])
        self.assertNotIn('eligible_models', matrix)
        rows = matrix['tasks']['DIRECT']['models']
        self.assertEqual(sum(row['status'] == 'provisional' for row in rows), 6)
        rejected = [row for row in rows if row['status'] == 'excluded']
        self.assertEqual([row['model_id'] for row in rejected], ['deepseek-v4-pro'])
        self.assertEqual(rejected[0]['exclusion_reasons'], ['coding:QUALITY_RULE_FAILED'])
        self.assertIsNone(rejected[0]['quality_scores']['knowledge'])
        self.assertEqual(self.catalog.filter_candidates(self.plan)['eligible_models'], {'DIRECT': []})

    def test_theoretical_mode_can_qualify_documented_scores_without_callable(self):
        self.plan['direct_task']['dimensions'] = ['reasoning']
        rows = self.catalog.theoretical_candidate_matrix(self.plan)['tasks']['DIRECT']['models']
        self.assertEqual({row['model_id'] for row in rows if row['status'] == 'qualified'},
                         {'claude-opus-5-5', 'deepseek-v4-pro'})
        self.assertTrue(all(not model['callable'] for model in self.catalog.models))

    def test_source_mismatch_and_unknown_bypass_fail_closed(self):
        model = self.catalog.models[0].copy()
        model['quality_source'] = None  # deliberate corruption, never emitted
        self.assertEqual(self.catalog.is_feasible(self.plan['direct_task'], model, self.catalog.policy), (False, 'QUALITY_SOURCE_MISMATCH'))
        with self.assertRaises(ContractError):
            self.catalog.is_feasible(self.plan['direct_task'], self.catalog.models[0], dict(self.catalog.policy, allow_unknown_quality=True))

    def test_tampered_source_is_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            target = Path(folder)
            shutil.copytree(ROOT/'configs', target/'configs')
            (target/'data/catalog').mkdir(parents=True)
            (target/'data/catalog/lmspeed.snapshot.json').write_bytes(b'[]')
            with self.assertRaises(ContractError):
                RealCatalog(target)

    def test_parser_rejects_non_table_content(self):
        with self.assertRaises(ValueError):
            extract('No classification table', 'coding', [], '2026-11-05')
