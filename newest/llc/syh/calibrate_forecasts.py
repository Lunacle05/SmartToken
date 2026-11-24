"""Fit historical token corrections on validation, then evaluate project test.

No task-execution model or remote API is used. Run as
``python -m syh.calibrate_forecasts --help`` from the project root.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import tempfile

# Frozen cohort constants; calibration does not depend on the external catalog builder.
NAMES=('Llama-3.1-8B-Instruct','Qwen3-8B','DeepSeek-R1-Distill-Qwen-7B',
       'DeepHermes-3-Llama-3-8B-Preview','gemma-2-9b-it')
DATASETS=('humaneval','mbpp','math500','aime')
from syh.recommendation_factory import forecast_text
from syh.src.calibration import (LIMITATIONS, TEMPLATE_VERSION, calibrate_prediction,
                                 fit_calibration)


MODEL_IDS = tuple(name.casefold() for name in NAMES)
PARQUET_COLUMNS = ['source', 'dataset', 'model_id', 'prompt', 'original_query',
                   'input_tokens', 'output_tokens', 'split']


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _json_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def original_question_id(original):
    """Match the project's whitespace/case normalization, across all sources."""
    if not isinstance(original, str) or not original.strip():
        raise ValueError('All population records require a nonempty original_query')
    return hashlib.sha256(' '.join(original.split()).casefold().encode()).hexdigest()


def select_cohort(records, *, model_ids=MODEL_IDS, datasets=DATASETS, max_groups_per_split=0):
    """Audit all source groups before label-independent reference selection."""
    if type(max_groups_per_split) is not int or max_groups_per_split < 0:
        raise ValueError('max_groups_per_split must be zero (all) or positive')
    if not model_ids or not datasets:
        raise ValueError('Nonempty reference models and datasets required')
    split_by_group = {}
    selected = {split: [] for split in ('train', 'valid', 'test')}
    population_records = 0
    for source in records:
        population_records += 1
        group = original_question_id(source.get('original_query'))
        split = source.get('split')
        if split not in selected:
            raise ValueError('Unknown project split in population')
        prior = split_by_group.setdefault(group, split)
        if prior != split:
            raise ValueError('Original question leakage across project splits (all-source audit)')
        if (source.get('source') != 'llmrouterbench' or source.get('model_id') not in model_ids
                or source.get('dataset') not in datasets):
            continue
        if not isinstance(source.get('prompt'), str) or not source['prompt'].strip():
            raise ValueError('Selected reference records require a nonempty prompt')
        selected[split].append(dict(source, group_id=group))
    selection = {}
    for split, rows in selected.items():
        groups = sorted({row['group_id'] for row in rows})
        # Never cap training statistics. Validation/test caps select entire
        # questions by hash, without inspecting model outcome or forecast error.
        keep = groups[:max_groups_per_split] if max_groups_per_split and split != 'train' else groups
        keep_set = set(keep)
        selected[split] = sorted((r for r in rows if r['group_id'] in keep_set),
                                key=lambda r: (r['group_id'], r['model_id'], r['prompt'], r['dataset']))
        selection[split] = dict(available_groups=len(groups), selected_groups=len(keep),
                                available_records=len(rows), selected_records=len(selected[split]),
                                groups_sha256=_json_hash(keep))
    return dict(rows=selected, selection=selection,
                population_records=population_records, population_groups=len(split_by_group),
                group_split_sha256=_json_hash(sorted(split_by_group.items())),
                leakage_check='all population sources, models and datasets; normalized original question')


def predictor_provenance(predictor_dir, *, population_sha256):
    """Bind calibration to the exact trained no-labels checkpoint and config."""
    predictor_dir = Path(predictor_dir)
    config_path = predictor_dir / 'model_config.json'
    config = json.loads(config_path.read_text(encoding='utf-8'))
    if (config.get('architecture') != 'model_aware_v3'
            or config.get('use_label_features') is not False or config.get('label_dimensions') != 0):
        raise ValueError('Calibration requires the verified model_aware_v3 no-labels variant')
    if config.get('records_sha256') != population_sha256:
        raise ValueError('Predictor training population hash mismatch')
    return dict(predictor_fingerprint=dict(checkpoint_sha256=sha256_file(predictor_dir / 'model.pt'),
                                          config_sha256=sha256_file(config_path),
                                          predictor_variant='no_labels'),
                template_version=TEMPLATE_VERSION, population_sha256=population_sha256,
                predictor_architecture=config['architecture'],
                predictor_checkpoint_selection=config.get('checkpoint_selection', 'validation selection'),
                predictor_feature_config=config.get('feature_config'),
                checkpoint_selected_on_validation=True)


def _tokens(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError('Historical output tokens and predictions must be finite and nonnegative')
    return value


def _predict_rows(rows, predictor, *, phase, progress_every):
    by_prompt = defaultdict(list)
    for row in rows:
        by_prompt[row['prompt']].append(row)
    output = []
    for index, (prompt, records) in enumerate(sorted(by_prompt.items()), 1):
        task = dict(subtask_id='DIRECT', instruction=prompt, input_refs=['original_prompt'],
                    dimensions=[], depends_on=[], output_type='text')
        text = forecast_text(task, prompt)
        mids = sorted({r['model_id'] for r in records})
        predictions = predictor.predict(text, mids)
        if not isinstance(predictions, dict) or set(predictions) != set(mids):
            raise ValueError('Predictor returned a different model set')
        for row in records:
            output.append(dict(group_id=row['group_id'], split=row['split'], model_id=row['model_id'],
                               dataset=row['dataset'], predicted_tokens=_tokens(predictions[row['model_id']]),
                               actual_tokens=_tokens(row['output_tokens']), input_chars=len(text),
                               prompt_sha256=hashlib.sha256(text.encode()).hexdigest()))
        if progress_every and (index % progress_every == 0 or index == len(by_prompt)):
            print(json.dumps(dict(phase=phase, prompts_completed=index, prompts_total=len(by_prompt))),
                  file=sys.stderr, flush=True)
    return sorted(output, key=lambda r: (r['group_id'], r['model_id'], r['prompt_sha256'], r['actual_tokens']))


def _error_metrics(errors):
    if not errors:
        return dict(records=0, mae=None, rmse=None, bias=None)
    return dict(records=len(errors), mae=sum(abs(e) for e in errors) / len(errors),
                rmse=math.sqrt(sum(e * e for e in errors) / len(errors)),
                bias=sum(errors) / len(errors))


def _summarize(rows):
    raw, corrected, baseline, widths, inside = [], [], [], [], []
    groups = defaultdict(list)
    rejected = Counter()
    for row in rows:
        raw.append(row['raw_prediction'] - row['actual_tokens'])
        corrected.append(row['corrected_prediction'] - row['actual_tokens'])
        if row['training_mean_baseline'] is not None:
            baseline.append(row['training_mean_baseline'] - row['actual_tokens'])
        interval = row['interval']
        groups[row['group_id']].append(row)
        if interval is None:
            rejected[row['reason']] += 1
        else:
            widths.append(interval['upper'] - interval['lower'])
            inside.append(interval['lower'] <= row['actual_tokens'] <= interval['upper'])
    complete_groups = [group for group in groups.values() if all(row['interval'] is not None for row in group)]
    group_inside = [all(row['interval']['lower'] <= row['actual_tokens'] <= row['interval']['upper']
                        for row in group) for group in complete_groups]
    return dict(records=len(rows), groups=len(groups), raw=_error_metrics(raw),
                corrected=_error_metrics(corrected), training_mean_baseline=_error_metrics(baseline),
                interval=dict(records=len(inside), coverage=sum(inside) / len(inside) if inside else None,
                              mean_width=sum(widths) / len(widths) if widths else None,
                              eligible_fraction=len(inside) / len(rows) if rows else None,
                              fully_eligible_groups=len(complete_groups),
                              group_coverage=sum(group_inside) / len(group_inside) if group_inside else None,
                              excluded_reason_counts=dict(sorted(rejected.items()))))


def evaluate_rows(artifact, rows, baselines):
    """Report fixed-artifact results without changing any calibration parameter."""
    scope = dict(predictor_fingerprint=artifact['provenance']['predictor_fingerprint'],
                 template_version=TEMPLATE_VERSION, task_type='direct',
                 has_materials=False, has_dependencies=False)
    evaluated = []
    for row in rows:
        applied = calibrate_prediction(artifact, model_id=row['model_id'],
                                      raw_prediction=row['predicted_tokens'],
                                      input_chars=row['input_chars'], scope=scope)
        evaluated.append(dict(row, raw_prediction=applied['raw_prediction'],
                              corrected_prediction=applied['corrected_prediction'],
                              interval=applied['interval'], applied=applied['applied'], reason=applied['reason'],
                              training_mean_baseline=baselines.get(row['model_id'], {}).get('mean_output_tokens')))
    return dict(overall=_summarize(evaluated),
                by_model={mid: _summarize([r for r in evaluated if r['model_id'] == mid])
                          for mid in sorted({r['model_id'] for r in evaluated})}, records=evaluated)


def _check_output_paths(output, report):
    if Path(output).resolve() == Path(report).resolve():
        raise ValueError('Artifact output and evaluation report must use different paths')
    for path in (output, report):
        # lexists also rejects dangling symlinks, which are not unused paths.
        if os.path.lexists(path):
            raise FileExistsError(f'Evidence path already exists; use a new versioned path: {path}')


def _write_json(path, data):
    """Publish complete JSON atomically without replacing a racing writer."""
    path = Path(path)
    if os.path.lexists(path):
        raise FileExistsError(f'Evidence path already exists; use a new versioned path: {path}')
    content = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + '\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    staged = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                         dir=path.parent, prefix=f'.{path.name}.', suffix='.tmp',
                                         delete=False) as stream:
            staged = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        # Same-directory hard-link creation is atomic and fails if destination
        # exists. Unlike replace/rename, it cannot clobber competing evidence.
        # Unsupported filesystems fail closed; no truncating fallback is used.
        os.link(staged, path)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)


def calibrate_records(records, predictor, *, provenance, output, report, model_ids=MODEL_IDS,
                      datasets=DATASETS, max_groups_per_split=0, coverage=.9, progress_every=25):
    """Freeze a validation-fitted artifact before generating test predictions."""
    _check_output_paths(output, report)
    cohort = select_cohort(records, model_ids=model_ids, datasets=datasets,
                           max_groups_per_split=max_groups_per_split)
    if not cohort['rows']['valid'] or not cohort['rows']['test']:
        raise ValueError('Both validation and untouched project test cohorts are required')
    baselines = {}
    for mid in model_ids:
        training = [r for r in cohort['rows']['train'] if r['model_id'] == mid]
        if training:
            baselines[mid] = dict(records=len(training), groups=len({r['group_id'] for r in training}),
                                 mean_output_tokens=sum(_tokens(r['output_tokens']) for r in training) / len(training))
    validation = _predict_rows(cohort['rows']['valid'], predictor, phase='validation', progress_every=progress_every)
    fitted_provenance = dict(provenance, model_ids=list(model_ids), datasets=list(datasets),
                             source='llmrouterbench', cohort_selection='normalized original question hash; no outcome filtering',
                             validation_selection=cohort['selection']['valid'])
    artifact = fit_calibration(validation, provenance=fitted_provenance, coverage=coverage)
    _write_json(output, artifact)
    artifact_sha256 = sha256_file(output)
    # Project test responses are first evaluated after the artifact is frozen.
    # Never refit, select a correction, or adjust thresholds using these results.
    test = _predict_rows(cohort['rows']['test'], predictor, phase='test', progress_every=progress_every)
    fit_ids = set(artifact['partition']['correction_group_ids'])
    calibration_ids = set(artifact['partition']['calibration_group_ids'])
    result = dict(report_version='historical-calibration-evaluation-v1', artifact_sha256=artifact_sha256,
                  provenance=fitted_provenance, selection=cohort['selection'],
                  population_audit={k: cohort[k] for k in ('population_records', 'population_groups',
                                                         'group_split_sha256', 'leakage_check')},
                  coverage_target=coverage, guaranteed_coverage=False,
                  checkpoint_selected_on_validation=True,
                  test_used_for_fitting=False, error_sign='prediction minus historical actual tokens',
                  training_mean_baselines=baselines,
                  validation_correction_fit=evaluate_rows(artifact, [r for r in validation if r['group_id'] in fit_ids], baselines),
                  validation_interval_calibration=evaluate_rows(artifact, [r for r in validation if r['group_id'] in calibration_ids], baselines),
                  test=evaluate_rows(artifact, test, baselines),
                  inference_api_calls=0, final_task_executions=0, new_task_actual_tokens=None,
                  limitations=list(LIMITATIONS) + [
                      'Historical observed output counts came from original benchmark generation settings; '
                      'fresh DL predictions use the proposed online Direct rendering.',
                      'Corrected test metrics include raw fallbacks for out-of-domain records. Interval '
                      'coverage uses only eligible records and reports exclusions explicitly.',
                      'Overall group coverage spans all available model records for a question; '
                      'per-model bands do not imply simultaneous coverage across models.',
                  ])
    if sha256_file(output) != artifact_sha256:
        raise ValueError('Fitted artifact changed during untouched test evaluation')
    _write_json(report, result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument('--records', type=Path, required=True)
    parser.add_argument('--llc-root', type=Path, default=root if (root/'pipeline.py').is_file() else root/'llc')
    parser.add_argument('--predictor-dir', type=Path)
    parser.add_argument('--encoder-path', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--coverage', type=float, default=.9)
    parser.add_argument('--max-groups-per-split', type=int, default=0,
                        help='0 uses all selected original questions; positive cap uses whole groups in hash order')
    parser.add_argument('--progress-every', type=int, default=25)
    args = parser.parse_args(argv)
    _check_output_paths(args.output, args.report)
    if not 0 < args.coverage < 1 or args.max_groups_per_split < 0 or args.progress_every < 0:
        parser.error('Invalid coverage, group cap or progress interval')
    predictor_dir = args.predictor_dir or args.llc_root / 'artifacts/token_predictor/no-labels'
    encoder_path = args.encoder_path or args.llc_root / 'artifacts/encoder'
    if not encoder_path.is_dir():
        parser.error('A local encoder directory is required; calibration never downloads an encoder')
    provenance = predictor_provenance(predictor_dir, population_sha256=sha256_file(args.records))
    # Heavy dependencies are lazy so the statistical core and CLI contract tests
    # remain runnable with the standard library alone.
    import pandas as pd
    sys.path.insert(0, str(args.llc_root.resolve()))
    from pipeline import PredictionPipeline
    pipeline = PredictionPipeline.load(mode='ml', device='cpu', predictor_dir=predictor_dir,
                                       encoder_path=encoder_path)
    if getattr(pipeline.predictor, 'use_label_features', None) is not False:
        raise ValueError('Loaded predictor is not the no-labels variant')
    if not set(MODEL_IDS).issubset(pipeline.model_ids):
        raise ValueError('Reference model IDs are missing from the trained predictor')
    frame = pd.read_parquet(args.records, columns=PARQUET_COLUMNS)
    records = (dict(zip(PARQUET_COLUMNS, values)) for values in frame[PARQUET_COLUMNS].itertuples(index=False, name=None))
    report = calibrate_records(records, pipeline.predictor, provenance=provenance, output=args.output,
                               report=args.report, coverage=args.coverage,
                               max_groups_per_split=args.max_groups_per_split, progress_every=args.progress_every)
    print(json.dumps(dict(artifact_sha256=report['artifact_sha256'], selection=report['selection'],
                          test_overall=report['test']['overall'], test_by_model=report['test']['by_model'],
                          inference_api_calls=0, guaranteed_coverage=False), allow_nan=False))


if __name__ == '__main__':
    main()
