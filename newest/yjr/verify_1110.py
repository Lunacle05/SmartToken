"""Review saved LY plans and recompute the archived eight-label evaluation."""
import csv
import hashlib
import json
from math import isclose
from pathlib import Path

from syh.src.contracts import envelope, require, validate_request
from yjr.src.plan_validation import validate_plan
from yjr.src.task_decomposer.ml_baselines import LABELS


REPO = Path(__file__).resolve().parents[1]
LY = REPO / 'ly/ly'
GOLD = LY / 'experiments/gold_test_v1'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def review_ly_plans():
    request = read_json(LY / 'fixtures/RunRequest.json')
    validate_request(request)
    paths = [LY / 'fixtures/TaskPlan.json', *sorted(GOLD.glob('smoke_task_plan*.json'))]
    report = []
    for path in paths:
        plan = read_json(path)
        tasks = validate_plan(plan)
        envelope(plan, request['request_id'])
        require(plan['direct_task']['instruction'] == request['original_prompt'], 'LY DIRECT prompt mismatch')
        require(len(tasks) <= request['constraints']['max_subtasks'], 'LY plan exceeds max_subtasks')
        report.append(dict(path=path.relative_to(REPO).as_posix(), request_id=plan['request_id'],
                           topological_order=[t['subtask_id'] for t in tasks],
                           dependencies={t['subtask_id']: t['depends_on'] for t in tasks},
                           split_dimensions=sorted({d for t in tasks for d in t['dimensions']}),
                           direct_dimensions=plan['direct_task']['dimensions']))
    return report


def recompute_f1():
    from pyarrow.parquet import read_table

    archive = GOLD / 'task_classifier_predictions.parquet'
    rows = read_table(archive, columns=['sample_id', *LABELS, *(f'{d}_prediction' for d in LABELS)]).to_pylist()
    if len({row['sample_id'] for row in rows}) != len(rows):
        raise ValueError('duplicate sample IDs in LY prediction archive')
    published = read_json(GOLD / 'task_classifier_metrics.json')
    if not rows or len(rows) != published['dataset']['rows']:
        raise ValueError('LY evaluation row count mismatch')

    def f1(tp, fp, fn):
        denominator = 2 * tp + fp + fn
        return 2 * tp / denominator if denominator else 0.0

    scores, totals = {}, [0, 0, 0, 0]
    for label in LABELS:
        pairs = [(row[label], row[f'{label}_prediction']) for row in rows]
        if any(actual not in (0, 1) or predicted not in (0, 1) for actual, predicted in pairs):
            raise ValueError(f'{label} contains non-binary or missing labels')
        tp, fp, fn, tn = (pairs.count(pair) for pair in ((1, 1), (0, 1), (1, 0), (0, 0)))
        scores[label] = dict(f1=f1(tp, fp, fn), support=tp+fn)
        totals[0] += tp
        totals[1] += fp
        totals[2] += fn
        totals[3] += tn
        reference = published['per_label'][label]
        if not isclose(scores[label]['f1'], reference['f1'], abs_tol=1e-12) or tp+fn != reference['positive_support']:
            raise ValueError(f'LY per-label result mismatch for {label}')
    macro = sum(row['f1'] for row in scores.values()) / len(scores)
    tp, fp, fn, tn = totals
    micro = f1(tp, fp, fn)
    # The LY report flattens the matrix before taking binary-class averages.
    flattened = dict(micro=(tp+tn)/sum(totals), macro=(micro+f1(tn, fn, fp))/2)
    for metric, value in flattened.items():
        if not isclose(value, published['overall'][metric]['f1'], abs_tol=1e-12):
            raise ValueError(f'LY published flattened binary {metric}-F1 mismatch')
    return dict(source=archive.relative_to(REPO).as_posix(),
                sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                label_source=published['dataset']['label_source'], rows=len(rows),
                multilabel_micro_f1=micro, multilabel_macro_f1=macro,
                ly_flattened_binary_f1=flattened, per_dimension=scores)


def main():
    with (GOLD / 'boundary_predictions.csv').open(encoding='utf-8-sig', newline='') as handle:
        errors = [{key: row[key] for key in ('review_id', 'cue', 'expected_boundaries', 'is_boundary', 'prediction')}
                  for row in csv.DictReader(handle) if row['correct'] == '0']
    print(json.dumps(dict(task_plans=review_ly_plans(), classifier=recompute_f1(),
                          archived_boundary_errors=errors), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
