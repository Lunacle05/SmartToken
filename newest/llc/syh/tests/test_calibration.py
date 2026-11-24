"""Behavior checks for validation-only empirical forecast calibration."""
from copy import deepcopy
import importlib.util
import math
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


PROVENANCE = {
    'predictor_fingerprint': {'checkpoint_sha256': 'a' * 64,
                              'config_sha256': 'b' * 64,
                              'predictor_variant': 'no_labels'},
    'template_version': 'recommendation-text-v1',
    'population_sha256': 'c' * 64,
}
SCOPE = dict(predictor_fingerprint=deepcopy(PROVENANCE['predictor_fingerprint']),
             template_version='recommendation-text-v1', task_type='direct',
             has_materials=False, has_dependencies=False)


def validation_rows(count=40):
    return [dict(group_id=f'question-{i}', split='valid', model_id='model-a',
                 predicted_tokens=100, actual_tokens=110, input_chars=100 + i)
            for i in range(count)]


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.find_spec('syh.src.calibration')
        self.assertIsNotNone(spec, 'The calibration implementation must exist')
        from syh.src import calibration
        self.calibration = calibration

    def test_test_outcomes_cannot_change_fitted_artifact(self):
        rows = validation_rows()
        rows.append(dict(group_id='test-only', split='test', model_id='model-a',
                         predicted_tokens=1, actual_tokens=999999, input_chars=9000))
        before = self.calibration.fit_calibration(rows, provenance=PROVENANCE)
        rows[-1].update(predicted_tokens=8888, actual_tokens=-1, input_chars=-1)
        after = self.calibration.fit_calibration(rows, provenance=PROVENANCE)
        self.assertEqual(before, after)
        self.assertEqual(before['models']['model-a']['correction_tokens'], 10)
        self.assertEqual(before['models']['model-a']['input_chars_max'], 139)

    def test_original_question_groups_are_disjoint_and_order_independent(self):
        rows = validation_rows()
        rows.extend(dict(row, model_id='model-b', actual_tokens=90) for row in list(rows))
        artifact = self.calibration.fit_calibration(rows, provenance=PROVENANCE)
        reversed_artifact = self.calibration.fit_calibration(list(reversed(rows)), provenance=PROVENANCE)
        self.assertEqual(artifact, reversed_artifact)
        partition = artifact['partition']
        fit = set(partition['correction_group_ids'])
        calibration = set(partition['calibration_group_ids'])
        self.assertFalse(fit & calibration)
        self.assertEqual(len(fit), 20)
        self.assertEqual(len(calibration), 20)
        self.assertEqual(len(fit | calibration), 40)
        self.assertEqual(artifact['models']['model-b']['correction_tokens'], -10)

    def test_cross_split_question_leakage_is_rejected(self):
        for other_split in ('train', 'test'):
            with self.subTest(split=other_split):
                rows = validation_rows()
                rows.append(dict(rows[0], split=other_split))
                with self.assertRaisesRegex(ValueError, 'leakage'):
                    self.calibration.fit_calibration(rows, provenance=PROVENANCE)

    def test_conservative_finite_sample_rank_is_not_a_lower_percentile(self):
        self.assertEqual(self.calibration.finite_sample_rank(20, .9), 19)
        self.assertEqual(self.calibration.finite_sample_rank(19, .95), 19)
        with self.assertRaisesRegex(ValueError, 'groups'):
            self.calibration.finite_sample_rank(5, .9)

    def test_ready_model_applies_nonnegative_rounded_correction(self):
        artifact = self.calibration.fit_calibration(validation_rows(), provenance=PROVENANCE)
        result = self.calibration.calibrate_prediction(artifact, model_id='model-a',
                     raw_prediction=100.4, input_chars=120, scope=SCOPE)
        self.assertTrue(result['applied'])
        self.assertEqual(result['raw_prediction'], 100.4)
        self.assertEqual(result['corrected_prediction'], 110)
        self.assertEqual(result['interval']['lower'], 110)
        self.assertEqual(result['interval']['upper'], 110)
        self.assertEqual(result['interval']['kind'], 'historical_reference')
        self.assertFalse(result['interval']['guaranteed_coverage'])
        negative_rows = [dict(row, actual_tokens=0) for row in validation_rows()]
        artifact = self.calibration.fit_calibration(negative_rows, provenance=PROVENANCE)
        result = self.calibration.calibrate_prediction(artifact, model_id='model-a',
                     raw_prediction=1, input_chars=120, scope=SCOPE)
        self.assertEqual(result['corrected_prediction'], 0)

    def test_unsupported_request_scope_keeps_the_raw_prediction(self):
        artifact = self.calibration.fit_calibration(validation_rows(), provenance=PROVENANCE)
        cases = [({}, 'scope_mismatch'),
                 (dict(SCOPE, has_materials=True), 'materials_present'),
                 (dict(SCOPE, has_dependencies=True), 'dependencies_present'),
                 (dict(SCOPE, task_type='subtask'), 'unsupported_task_type'),
                 (dict(SCOPE, template_version='changed'), 'template_mismatch'),
                 (dict(SCOPE, predictor_fingerprint={'config_sha256': 'changed'}), 'predictor_mismatch')]
        for scope, reason in cases:
            with self.subTest(reason=reason):
                result = self.calibration.calibrate_prediction(artifact, model_id='model-a',
                         raw_prediction=123, input_chars=120, scope=scope)
                self.assertFalse(result['applied'])
                self.assertEqual(result['reason'], reason)
                self.assertEqual(result['corrected_prediction'], 123)
                self.assertIsNone(result['interval'])

    def test_unknown_model_and_out_of_range_input_are_not_corrected(self):
        artifact = self.calibration.fit_calibration(validation_rows(), provenance=PROVENANCE)
        for model_id, chars, reason in [('unknown', 120, 'unknown_model'),
                                       ('model-a', 99, 'input_out_of_range'),
                                       ('model-a', 140, 'input_out_of_range'),
                                       ('model-a', None, 'invalid_input_chars')]:
            result = self.calibration.calibrate_prediction(artifact, model_id=model_id,
                     raw_prediction=123, input_chars=chars, scope=SCOPE)
            self.assertEqual(result['reason'], reason)
            self.assertFalse(result['applied'])

    def test_insufficient_groups_fail_closed(self):
        artifact = self.calibration.fit_calibration(validation_rows(10), provenance=PROVENANCE)
        result = self.calibration.calibrate_prediction(artifact, model_id='model-a',
                     raw_prediction=100, input_chars=105, scope=SCOPE)
        self.assertFalse(result['applied'])
        self.assertEqual(result['reason'], 'insufficient_groups')
        self.assertIsNone(result['interval'])

    def test_nonfinite_validation_data_and_unverified_provenance_fail(self):
        for key in ('actual_tokens', 'predicted_tokens', 'input_chars'):
            rows = validation_rows()
            rows[0][key] = math.nan
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.calibration.fit_calibration(rows, provenance=PROVENANCE)
        for provenance in ({}, dict(PROVENANCE, template_version='other'),
                           dict(PROVENANCE, predictor_fingerprint={})):
            with self.assertRaises(ValueError):
                self.calibration.fit_calibration(validation_rows(), provenance=provenance)

    def test_interval_partition_outcomes_do_not_fit_the_bias(self):
        rows = validation_rows()
        before = self.calibration.fit_calibration(rows, provenance=PROVENANCE)
        cal_groups = set(before['partition']['calibration_group_ids'])
        changed = [dict(row, actual_tokens=210) if row['group_id'] in cal_groups else row for row in rows]
        after = self.calibration.fit_calibration(changed, provenance=PROVENANCE)
        self.assertEqual(after['models']['model-a']['correction_tokens'], 10)
        self.assertEqual(after['models']['model-a']['radius_tokens'], 100)

    def test_repeated_records_do_not_inflate_independent_group_count(self):
        rows = validation_rows(10)
        rows = [dict(row, actual_tokens=110 + repeat) for row in rows for repeat in range(30)]
        artifact = self.calibration.fit_calibration(rows, provenance=PROVENANCE)
        model = artifact['models']['model-a']
        self.assertEqual(model['fit_groups'], 5)
        self.assertEqual(model['calibration_groups'], 5)
        self.assertEqual(model['status'], 'insufficient_groups')

    def test_band_uses_nineteenth_of_twenty_group_maxima(self):
        rows = validation_rows()
        initial = self.calibration.fit_calibration(rows, provenance=PROVENANCE)
        calibration_ids = initial['partition']['calibration_group_ids']
        values = {group: index for index, group in enumerate(calibration_ids)}
        varied = []
        for row in rows:
            varied.append(row)
            if row['group_id'] in values:
                varied.append(dict(row, actual_tokens=110 + values[row['group_id']]))
        artifact = self.calibration.fit_calibration(varied, provenance=PROVENANCE)
        self.assertEqual(artifact['models']['model-a']['correction_tokens'], 10)
        self.assertEqual(artifact['models']['model-a']['residual_rank'], 19)
        self.assertEqual(artifact['models']['model-a']['radius_tokens'], 18)

    def test_corrupt_ready_artifact_cannot_bypass_minimum_groups(self):
        artifact = self.calibration.fit_calibration(validation_rows(), provenance=PROVENANCE)
        for change in ({'fit_groups': 0}, {'calibration_groups': 1}, {'residual_rank': 1},
                       {'radius_tokens': -1}, {'correction_tokens': math.inf}):
            changed = deepcopy(artifact)
            changed['models']['model-a'].update(change)
            result = self.calibration.calibrate_prediction(changed, model_id='model-a',
                       raw_prediction=100, input_chars=120, scope=SCOPE)
            with self.subTest(change=change):
                self.assertFalse(result['applied'])
                self.assertEqual(result['reason'], 'invalid_artifact')

    def test_unknown_or_invalid_input_is_never_interpreted_as_safe_scope(self):
        artifact = self.calibration.fit_calibration(validation_rows(), provenance=PROVENANCE)
        for field, value in [('has_dependencies', None), ('has_materials', 0)]:
            result = self.calibration.calibrate_prediction(artifact, model_id='model-a',
                       raw_prediction=100, input_chars=120, scope=dict(SCOPE, **{field: value}))
            self.assertEqual(result['reason'], 'scope_mismatch')
        for raw in (-1, True, math.nan, math.inf):
            result = self.calibration.calibrate_prediction(artifact, model_id='model-a',
                       raw_prediction=raw, input_chars=120, scope=SCOPE)
            self.assertEqual(result['reason'], 'invalid_raw_prediction')


class CalibrationCliTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.find_spec('syh.calibrate_forecasts')
        self.assertIsNotNone(spec, 'The real-record calibration CLI must exist')
        from syh import calibrate_forecasts
        self.cli = calibrate_forecasts

    def record(self, original='question', split='valid', **overrides):
        return dict(dict(source='llmrouterbench', dataset='humaneval', model_id='model-a',
                         original_query=original, prompt=original, split=split,
                         input_tokens=8, output_tokens=110), **overrides)

    def test_cohort_checks_leakage_against_excluded_source_training(self):
        rows = [self.record(' Shared   Question ', 'valid'),
                self.record('shared question', 'train', source='another-source', model_id='outside-model')]
        with self.assertRaisesRegex(ValueError, 'leakage'):
            self.cli.select_cohort(rows, model_ids=['model-a'], datasets=['humaneval'])

    def test_cohort_limit_is_order_independent_and_groups_all_model_rows(self):
        rows = [self.record(f'question {i}', model_id=mid) for i in range(12) for mid in ('model-a', 'model-b')]
        before = self.cli.select_cohort(rows, model_ids=['model-a', 'model-b'], datasets=['humaneval'], max_groups_per_split=5)
        after = self.cli.select_cohort(list(reversed(rows)), model_ids=['model-a', 'model-b'], datasets=['humaneval'], max_groups_per_split=5)
        self.assertEqual(before, after)
        self.assertEqual(len(before['rows']['valid']), 10)
        self.assertEqual(before['selection']['valid']['selected_groups'], 5)
        self.assertEqual(before['selection']['valid']['available_groups'], 12)

    def test_real_rendering_shared_predictions_and_frozen_artifact_precede_test(self):
        from syh.recommendation_factory import SYSTEM_INSTRUCTION
        records = [self.record(f'validation-{i:03}', model_id=mid)
                   for i in range(40) for mid in ('model-a', 'model-b')]
        records += [self.record('test-prompt-01', 'test', model_id=mid, output_tokens=120)
                    for mid in ('model-a', 'model-b')]
        records += [self.record('training-only', 'train', model_id=mid, output_tokens=80)
                    for mid in ('model-a', 'model-b')]
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            output, report_path = Path(directory) / 'artifact.json', Path(directory) / 'report.json'
            class Predictor:
                def predict(inner, text, mids):
                    calls.append((text, list(mids)))
                    if text.endswith('test-prompt-01'):
                        self.assertTrue(output.exists(), 'Fit artifact must be frozen before test prediction')
                    return {mid: 100 for mid in mids}
            result = self.cli.calibrate_records(records, Predictor(), provenance=PROVENANCE,
                        output=output, report=report_path, model_ids=['model-a', 'model-b'],
                        datasets=['humaneval'], progress_every=0)
            artifact = json.loads(output.read_text(encoding='utf-8'))
            report = json.loads(report_path.read_text(encoding='utf-8'))
            self.assertEqual(result, report)
            self.assertEqual(artifact['models']['model-a']['correction_tokens'], 10)
            self.assertEqual(report['test']['overall']['raw']['mae'], 20)
            self.assertEqual(report['test']['overall']['corrected']['mae'], 10)
            self.assertEqual(report['test']['overall']['training_mean_baseline']['mae'], 40)
            self.assertEqual(report['test']['overall']['interval']['coverage'], 0)
            self.assertEqual(report['test']['overall']['interval']['records'], 2)
            self.assertFalse(report['guaranteed_coverage'])
            self.assertIsNone(report['new_task_actual_tokens'])
            self.assertEqual(report['inference_api_calls'], 0)
        self.assertEqual(len(calls), 41)
        self.assertEqual(calls[0][0][:len(SYSTEM_INSTRUCTION) + 1], SYSTEM_INSTRUCTION + '\n')
        self.assertTrue(all(mids == ['model-a', 'model-b'] for _, mids in calls))
        self.assertFalse(any(text.endswith('training-only') for text, _ in calls))

    def test_test_changes_only_evaluation_not_artifact_or_baseline(self):
        records = [self.record(f'validation-{i:03}') for i in range(40)]
        records += [self.record('test-prompt-01', 'test'), self.record('train-question', 'train', output_tokens=80)]
        class Predictor:
            def predict(self, text, mids):
                return {mid: 100 for mid in mids}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            reports, artifacts = [], []
            for index, actual in enumerate([110, 9999]):
                varied = [dict(row, output_tokens=actual) if row['split'] == 'test' else row for row in records]
                output = path / f'artifact-{index}.json'
                reports.append(self.cli.calibrate_records(varied, Predictor(), provenance=PROVENANCE,
                    output=output, report=path / f'report-{index}.json', model_ids=['model-a'],
                    datasets=['humaneval'], progress_every=0))
                artifacts.append(output.read_bytes())
        self.assertEqual(artifacts[0], artifacts[1])
        self.assertEqual(reports[0]['training_mean_baselines'], reports[1]['training_mean_baselines'])
        self.assertNotEqual(reports[0]['test']['overall']['raw']['mae'], reports[1]['test']['overall']['raw']['mae'])

    def test_fingerprint_rejects_label_variant_or_wrong_population(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'model.pt').write_bytes(b'fixture checkpoint')
            config = dict(architecture='model_aware_v3', use_label_features=False, label_dimensions=0,
                          records_sha256='c' * 64)
            (path / 'model_config.json').write_text(json.dumps(config), encoding='utf-8')
            fingerprint = self.cli.predictor_provenance(path, population_sha256='c' * 64)
            self.assertEqual(fingerprint['predictor_fingerprint']['predictor_variant'], 'no_labels')
            with self.assertRaisesRegex(ValueError, 'population'):
                self.cli.predictor_provenance(path, population_sha256='d' * 64)
            config['use_label_features'] = True
            (path / 'model_config.json').write_text(json.dumps(config), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'no-labels'):
                self.cli.predictor_provenance(path, population_sha256='c' * 64)

    def test_out_of_domain_evaluation_reports_the_full_denominator(self):
        from syh.src.calibration import fit_calibration
        artifact = fit_calibration(validation_rows(), provenance=PROVENANCE)
        rows = [dict(group_id='heldout', split='test', model_id='model-a',
                     predicted_tokens=100, actual_tokens=110, input_chars=120),
                dict(group_id='heldout-large', split='test', model_id='model-a',
                     predicted_tokens=100, actual_tokens=120, input_chars=99999)]
        result = self.cli.evaluate_rows(artifact, rows, {'model-a': {'mean_output_tokens': 80}})
        self.assertEqual(result['overall']['records'], 2)
        self.assertEqual(result['overall']['corrected']['mae'], 10)
        self.assertEqual(result['overall']['interval']['coverage'], 1)
        self.assertEqual(result['overall']['interval']['eligible_fraction'], .5)
        self.assertEqual(result['overall']['interval']['excluded_reason_counts'], {'input_out_of_range': 1})

    def test_existing_output_or_report_is_rejected_before_inference_or_mutation(self):
        records = [self.record(f'validation-{i:03}') for i in range(40)]
        records.append(self.record('test-prompt-01', 'test'))
        calls = []
        class Predictor:
            def predict(self, text, mids):
                calls.append(text)
                return {mid: 100 for mid in mids}
        for existing_name in ('artifact', 'report'):
            with self.subTest(existing=existing_name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                existing = root / f'{existing_name}.json'
                existing.write_bytes(b'preserved earlier evidence\n')
                paths = {existing_name: existing}
                paths['report' if existing_name == 'artifact' else 'artifact'] = root / 'new-directory' / 'new.json'
                with self.assertRaises(FileExistsError):
                    self.cli.calibrate_records(records, Predictor(), provenance=PROVENANCE,
                        output=paths['artifact'], report=paths['report'], model_ids=['model-a'],
                        datasets=['humaneval'], progress_every=0)
                self.assertEqual(existing.read_bytes(), b'preserved earlier evidence\n')
                self.assertFalse((root / 'new-directory').exists())
                self.assertEqual(calls, [])

    def test_atomic_json_publication_preserves_winner_of_creation_race(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'artifact.json'
            real_link = os.link
            def publish_after_competitor(source, destination, **kwargs):
                self.assertFalse(output.exists(), 'Readers must not see partially written JSON')
                self.assertEqual(json.loads(Path(source).read_text(encoding='utf-8')), {'complete': [1, 2, 3]})
                output.write_bytes(b'competing completed evidence\n')
                return real_link(source, destination, **kwargs)
            with patch('os.link', side_effect=publish_after_competitor):
                with self.assertRaises(FileExistsError):
                    self.cli._write_json(output, {'complete': [1, 2, 3]})
            self.assertEqual(output.read_bytes(), b'competing completed evidence\n')
            self.assertEqual(list(Path(directory).iterdir()), [output])

    def test_cli_existing_paths_fail_before_data_or_model_loading(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / 'report.json'
            report.write_bytes(b'previous report')
            try:
                self.cli.main(['--records', str(root / 'absent.parquet'),
                               '--output', str(root / 'new-artifact.json'), '--report', str(report)])
            except (Exception, SystemExit) as error:
                self.assertIsInstance(error, FileExistsError, 'Existing evidence must be checked before data or encoder loading')
            else:
                self.fail('An existing report path must be rejected')
            self.assertEqual(report.read_bytes(), b'previous report')
            self.assertFalse((root / 'new-artifact.json').exists())


if __name__ == '__main__':
    unittest.main()
