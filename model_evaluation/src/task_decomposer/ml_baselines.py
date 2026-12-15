"""Offline hashed character n-grams + eight binary logistic regressions.

This is a lightweight baseline, NOT Sentence Transformer. Only labels are
predicted: generating executable TaskPlans remains LY's responsibility.
"""
import argparse
import csv
import hashlib
import json
import math
import random
import unicodedata
from pathlib import Path

LABELS = ('agents', 'coding', 'reasoning', 'knowledge', 'math', 'multilingual',
          'multimodal', 'instruction_following')


def canonical(text):
    return ''.join(unicodedata.normalize('NFKC', text).casefold().split())


def validate_dataset(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError('dataset must be a nonempty list')
    owners = {key: {} for key in ('id', 'group_id', 'text')}
    splits = {s: [] for s in ('train', 'val', 'test')}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('sample must be an object')
        for key in ('id', 'group_id', 'text'):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f'missing/empty {key}')
            if key != 'text' and row[key] != row[key].strip():
                raise ValueError(f'{key} must not contain surrounding whitespace')
        split, labels = row.get('split'), row.get('labels')
        if split not in splits:
            raise ValueError('LY must provide train/val/test split')
        if not isinstance(labels, list) or not labels or any(x not in LABELS for x in labels) or len(set(labels)) != len(labels):
            raise ValueError('nonempty, unique eight-dimension labels required')
        for key in owners:
            value = canonical(row[key]) if key == 'text' else row[key]
            if not value:
                raise ValueError('empty normalized text')
            if value in owners[key] and (key == 'id' or owners[key][value] != split):
                raise ValueError(f'duplicate ID or cross-split leakage: {key}')
            owners[key][value] = split
        splits[split].append(row)
    if any(not rows for rows in splits.values()):
        raise ValueError('train/val/test must all be nonempty')
    for label in LABELS:
        positives = sum(label in r['labels'] for r in splits['train'])
        if positives in (0, len(splits['train'])):
            raise ValueError(f'train needs positive and negative examples: {label}')
    return splits


def features(text, size):
    if not isinstance(text, str) or not canonical(text):
        raise ValueError('inference text must be nonempty')
    text = canonical(text)
    values = {}
    for n in (1, 2, 3):
        for i in range(len(text) - n + 1):
            k = int.from_bytes(hashlib.blake2b(text[i:i+n].encode(), digest_size=8).digest(), 'big') % size
            values[k] = values.get(k, 0) + 1
    norm = math.sqrt(sum(x*x for x in values.values()))
    return {k: v / norm for k, v in values.items()}


def sigmoid(x):
    return 1 / (1 + math.exp(-max(-40, min(40, x))))


class Classifier:
    def __init__(self, size=2048, thresholds=None):
        if type(size) is not int or size < 8:
            raise ValueError('feature size must be integer >= 8')
        self.size = size
        self.weights = [[0.0] * size for _ in LABELS]
        self.bias = [0.0] * len(LABELS)
        self.thresholds = dict.fromkeys(LABELS, 0.5) if thresholds is None else dict(thresholds)
        if set(self.thresholds) != set(LABELS) or any(type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1 for v in self.thresholds.values()):
            raise ValueError('thresholds require all eight labels with finite values in [0,1]')

    def fit(self, train, *, epochs=80, learning_rate=0.5, seed=42, balanced=False):
        if type(epochs) is not int or epochs < 1 or not math.isfinite(learning_rate) or learning_rate <= 0:
            raise ValueError('invalid training settings')
        # Validate full data before calling fit; avoid empty/single-class direct usage.
        if not train or any(sum(d in r['labels'] for r in train) in (0, len(train)) for d in LABELS):
            raise ValueError('training requires both classes for each dimension')
        samples = [(features(r['text'], self.size), set(r['labels'])) for r in train]
        # Compute weights from train only; val/test prevalence must not affect fitting.
        if type(balanced) is not bool:
            raise ValueError('balanced must be bool')
        positive = {d: sum(d in r['labels'] for r in train) for d in LABELS}
        weights = {d: (len(train)/(2*positive[d]), len(train)/(2*(len(train)-positive[d])))
                   if balanced else (1.0, 1.0) for d in LABELS}
        rng = random.Random(seed)
        for _ in range(epochs):
            rng.shuffle(samples)
            for x, labels in samples:
                for j, label in enumerate(LABELS):
                    w = self.weights[j]
                    error = sigmoid(self.bias[j] + sum(w[k]*v for k, v in x.items())) - (label in labels)
                    error *= weights[label][0 if label in labels else 1]
                    for k, v in x.items():
                        w[k] -= learning_rate * error * v
                    self.bias[j] -= learning_rate * error
        return self

    def predict(self, text):
        x = features(text, self.size)
        scores = {d: sigmoid(self.bias[j] + sum(self.weights[j][k]*v for k, v in x.items())) for j, d in enumerate(LABELS)}
        # Empty label prediction is preserved for evaluation; LY must review it
        # before constructing a TaskPlan. Never silently choose an arbitrary label.
        return [d for d in LABELS if scores[d] >= self.thresholds[d]], scores

    def save(self, path):
        Path(path).write_text(json.dumps(dict(baseline='hashed-char-logistic-v1', labels=LABELS,
            size=self.size, weights=self.weights, bias=self.bias, thresholds=self.thresholds)), encoding='utf-8')

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        if data['baseline'] != 'hashed-char-logistic-v1' or data['labels'] != list(LABELS):
            raise ValueError('incompatible artifact')
        model = cls(data['size'], data['thresholds'])
        if len(data['weights']) != 8 or any(len(w) != model.size for w in data['weights']) or len(data['bias']) != 8:
            raise ValueError('invalid weight shape')
        if any(type(v) not in (int, float) or not math.isfinite(v) for w in data['weights'] + [data['bias']] for v in w):
            raise ValueError('invalid weights')
        model.weights, model.bias = data['weights'], data['bias']
        return model


def evaluate(model, rows):
    if not rows:
        raise ValueError('cannot evaluate empty dataset')
    counts = {d: [0, 0, 0] for d in LABELS}
    empty = 0
    for row in rows:
        predicted, _ = model.predict(row['text'])
        empty += not predicted
        for d in LABELS:
            p, t = d in predicted, d in row['labels']
            counts[d][0] += p and t
            counts[d][1] += p and not t
            counts[d][2] += not p and t
    def f1(c):
        tp, fp, fn = c
        return 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0
    per_label = {d: f1(c) for d, c in counts.items()}
    return dict(macro_f1=sum(per_label.values())/8,
                micro_f1=f1([sum(c[i] for c in counts.values()) for i in range(3)]),
                per_label_f1=per_label, n=len(rows), empty_predictions=empty,
                support={d: sum(d in r['labels'] for r in rows) for d in LABELS})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', required=True, help='JSON list with LY-owned splits')
    parser.add_argument('--output', required=True)
    parser.add_argument('--thresholds', help='JSON eight-label threshold mapping; tune on val only')
    parser.add_argument('--synthetic', action='store_true', help='mark smoke evidence, never formal F1')
    args = parser.parse_args()
    rows = json.loads(Path(args.dataset).read_text(encoding='utf-8'))
    splits = validate_dataset(rows)
    if any(r['id'].startswith('synthetic-') for r in rows) and not args.synthetic:
        parser.error('synthetic samples require --synthetic; do not report as real evaluation')
    thresholds = json.loads(Path(args.thresholds).read_text(encoding='utf-8')) if args.thresholds else None
    model = Classifier(thresholds=thresholds).fit(splits['train'])
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    model.save(output / 'classifier.json')
    report = dict(data_kind='synthetic' if args.synthetic else 'LY-supplied (provenance requires review)',
                  seed=42, epochs=80, learning_rate=0.5, baseline='hashed-char-logistic-v1',
                  dataset_sha256=hashlib.sha256(Path(args.dataset).read_bytes()).hexdigest(),
                  thresholds=model.thresholds,
                  metrics={s: evaluate(model, splits[s]) for s in ('val', 'test')})
    (output / 'metrics.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    with (output / 'task_ml_metrics.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['data_kind', 'split', 'n', 'macro_f1', 'micro_f1'])
        for split, metric in report['metrics'].items():
            writer.writerow([report['data_kind'], split, metric['n'], metric['macro_f1'], metric['micro_f1']])
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
