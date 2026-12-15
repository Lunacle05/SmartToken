"""Train-only fitting, validation-only selection, one final held-out test report."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from model_evaluation.src.task_decomposer.ml_baselines import Classifier, LABELS, validate_dataset, evaluate


def tune_thresholds(model, validation, grid=(0.25, 0.35, 0.5, 0.65, 0.75)):
    if not validation or any(r.get('split') != 'val' for r in validation):
        raise ValueError('threshold selection requires validation rows only')
    if not grid or any(type(v) not in (int, float) or not math.isfinite(v) or not 0 < v < 1 for v in grid):
        raise ValueError('threshold grid must be finite values between 0 and 1')
    probabilities = [model.predict(r['text'])[1] for r in validation]
    selected, curves = {}, {}
    for label in LABELS:
        truth = [label in r['labels'] for r in validation]
        curves[label] = []
        for threshold in sorted(set(grid)):
            predicted = [p[label] >= threshold for p in probabilities]
            tp = sum(p and t for p, t in zip(predicted, truth))
            fp = sum(p and not t for p, t in zip(predicted, truth))
            fn = sum(not p and t for p, t in zip(predicted, truth))
            f1 = 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0
            curves[label].append(dict(threshold=threshold, f1=f1))
        # No validation positives: cannot infer a useful label threshold.
        selected[label] = (max(curves[label], key=lambda r: (r['f1'], -abs(r['threshold']-0.5), -r['threshold']))['threshold']
                           if any(truth) else 0.5)
    return selected, curves


def run_experiment(rows, output, *, synthetic=False, configs=None):
    splits = validate_dataset(rows)
    if any(r['id'].startswith('synthetic-') for r in rows) and not synthetic:
        raise ValueError('synthetic data requires explicit synthetic=True')
    configs = configs or [dict(epochs=40, learning_rate=0.3, balanced=False),
                          dict(epochs=80, learning_rate=0.5, balanced=False),
                          dict(epochs=80, learning_rate=0.3, balanced=True)]
    trials, best = [], None
    for index, config in enumerate(configs):
        model = Classifier().fit(splits['train'], seed=42, **config)
        fixed = evaluate(model, splits['val'])
        thresholds, curve = tune_thresholds(model, splits['val'])
        model.thresholds = thresholds
        validation = evaluate(model, splits['val'])
        trials.append(dict(trial=index, config=config, fixed_validation=fixed,
                           tuned_validation=validation, thresholds=thresholds, threshold_curves=curve))
        rank = (validation['macro_f1'], validation['micro_f1'], -index)
        if best is None or rank > best[0]:
            best = (rank, index, model)
    _, index, model = best
    test = evaluate(model, splits['test'])  # Test is never used for selection.
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    model.save(output / 'classifier.json')
    errors = []
    for row in splits['test']:
        predicted, scores = model.predict(row['text'])
        if set(predicted) != set(row['labels']):
            errors.append(dict(id=row['id'], group_id=row['group_id'], true_labels=row['labels'],
                               predicted_labels=predicted, scores=scores))
    imbalance = {split: {label: dict(positive=sum(label in r['labels'] for r in data),
                                   negative=sum(label not in r['labels'] for r in data))
                         for label in LABELS} for split, data in splits.items()}
    report = dict(data_kind='synthetic' if synthetic else 'LY-supplied; provenance requires review',
                  dataset_sha256=hashlib.sha256(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
                  selected_trial=index, seed=42, selection='validation macro-F1, micro-F1, stable trial order',
                  trials=trials, imbalance=imbalance, test=test, test_errors=errors,
                  limitations=['Template synthetic F1 does not measure real generalization'] if synthetic else
                              ['Real data provenance, group assignment and label completeness require LY sign-off'])
    (output / 'analysis.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    with (output / 'task_ml_metrics.csv').open('w', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['data_kind', 'split', 'selected_trial', 'n', 'macro_f1', 'micro_f1', 'empty_predictions'])
        for split, metric in [('val', trials[index]['tuned_validation']), ('test', test)]:
            writer.writerow([report['data_kind'], split, index, metric['n'], metric['macro_f1'], metric['micro_f1'], metric['empty_predictions']])
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--synthetic', action='store_true')
    args = parser.parse_args()
    report = run_experiment(json.loads(Path(args.dataset).read_text(encoding='utf-8')), args.output, synthetic=args.synthetic)
    print(json.dumps({key: report[key] for key in ('data_kind', 'selected_trial', 'test')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
