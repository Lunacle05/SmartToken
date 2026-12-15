"""Recover historical capability scores from the exact Token training population."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path


LABELS = ('agents', 'coding', 'reasoning', 'knowledge', 'math',
          'multilingual', 'multimodal', 'instruction_following')


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def record_key(dataset, prompt, original, inputs, outputs):
    return dataset, prompt.strip(), original.strip(), int(inputs), int(outputs)


def score_summary(rows):
    if not rows:
        return dict(records=0, score=None)
    return dict(records=len(rows), score=sum(r['score'] for r in rows)/len(rows))


def aggregate(rows):
    """Use binary objective records and existing category proxies per split."""
    output = {}
    for split in ('train', 'valid', 'test'):
        selected = [r for r in rows if r['split']==split]
        dimensions = {}
        for dim in LABELS:
            evidence = [r for r in selected if dim in r['dimensions'] and r['objective_binary']]
            datasets = sorted({r['dataset'] for r in evidence})
            dimensions[dim] = dict(score_summary(evidence), datasets=datasets,
                                   status='historical_category_proxy' if evidence else 'no_matching_evidence')
        output[split] = dimensions
    return output


def build(raw_root, records_path, mapping_report, mapping_rules, deployed_weights=None, trained_weights=None):
    import pandas as pd
    mapping = json.loads(Path(mapping_report).read_text(encoding='utf-8'))
    rules = json.loads(Path(mapping_rules).read_text(encoding='utf-8'))
    records_hash = sha256(records_path)
    if mapping.get('records_sha256') != records_hash:
        raise ValueError('Normalized training population hash mismatch')
    frame = pd.read_parquet(records_path)
    if len(frame) != mapping['records'] or frame['split'].value_counts().to_dict() != mapping['split_counts']:
        raise ValueError('Normalized training split counts mismatch')
    frame = frame[frame.model_id.eq('qwen3-8b') & frame.source.eq('llmrouterbench')]
    raw, conflicts, sources, benchmarks = {}, set(), [], []
    for path in sorted(Path(raw_root).rglob('*.json')):
        if path.parent.name != 'Qwen3-8B':
            continue
        document = json.loads(path.read_text(encoding='utf-8'))
        if document.get('model_name') != 'Qwen3-8B' or document.get('demo') is True:
            raise ValueError('Unexpected model identity or demo source')
        dataset = document['dataset_name']
        scores = []
        for index, record in enumerate(document['records']):
            score = record.get('score')
            if type(score) not in (int,float) or not math.isfinite(score) or not 0<=score<=1:
                continue
            scores.append(float(score))
            if not isinstance(record.get('prompt'), str) or not isinstance(record.get('origin_query'), str):
                continue
            if not record.get('prompt_tokens') or not record.get('completion_tokens'):
                continue
            key = record_key(dataset, record['prompt'], record['origin_query'],
                             record['prompt_tokens'], record['completion_tokens'])
            if key in raw and raw[key]['score'] != score:
                conflicts.add(key)
            raw[key] = dict(score=float(score), source_file=path.relative_to(raw_root).as_posix(), index=index)
        objective = bool(scores) and all(s in (0,1) for s in scores) and not dataset.startswith('arenahard')
        sources.append(dict(path=path.relative_to(raw_root).as_posix(), sha256=sha256(path),
                            records=len(document['records']), model_name=document['model_name']))
        benchmarks.append(dict(dataset=dataset, raw_records=len(document['records']), valid_scores=len(scores),
                               mean_score=sum(scores)/len(scores) if scores else None,
                               published_performance=document.get('performance'),
                               objective_binary=objective,
                               scoring_scope='objective_binary' if objective else 'separate_judge_metric'))
    kinds = {b['dataset']: b['objective_binary'] for b in benchmarks}
    matched, omitted, grouped_questions = [], [], defaultdict(set)
    for row in frame.itertuples(index=False):
        key = record_key(row.dataset,row.prompt,row.original_query,row.input_tokens,row.output_tokens)
        if key not in raw or key in conflicts:
            omitted.append(dict(dataset=row.dataset, split=row.split,
                                reason='conflicting_score' if key in conflicts else 'no_matching_raw_score'))
            continue
        dimensions = list(row.dimensions) if row.label_source=='dataset_proxy' else []
        expected = rules['categories']['llmrouterbench'].get(row.dataset) or []
        if set(dimensions) != set(expected):
            raise ValueError('Task category mapping differs from predictor annotations')
        question = ' '.join(row.original_query.split()).casefold()
        grouped_questions[question].add(row.split)
        matched.append(dict(dataset=row.dataset, split=row.split, dimensions=dimensions,
                            objective_binary=kinds[row.dataset], **raw[key]))
    if any(len(splits)>1 for splits in grouped_questions.values()):
        raise ValueError('Original question appears in multiple project splits')
    if not matched:
        raise ValueError('No matched Qwen score records')
    by_benchmark = []
    for benchmark in benchmarks:
        dataset_rows = [r for r in matched if r['dataset']==benchmark['dataset']]
        by_benchmark.append(dict(benchmark, normalized_splits={
            split:score_summary([r for r in dataset_rows if r['split']==split])
            for split in ('train','valid','test')}))
    weights = None
    if deployed_weights and trained_weights:
        deployed, trained = sha256(deployed_weights), sha256(trained_weights)
        if deployed != trained:
            raise ValueError('Deployed predictor differs from this training run')
        weights = dict(deployed_sha256=deployed, trained_sha256=trained, matched=True)
    dimensions = aggregate(matched)
    provenance = dict(raw_files=sources, normalized_records_sha256=records_hash,
                      mapping_version=rules['version'], reference_split='train',
                      scoring='record_weighted_binary_objective_only_v1')
    source_id = hashlib.sha256(json.dumps(provenance,sort_keys=True).encode()).hexdigest()
    return dict(model_id='qwen3-8b', raw_model_name='Qwen3-8B', source='LLMRouterBench',
                source_url='https://github.com/ynulihao/LLMRouterBench',
                quality_source='llmrouterbench-project-train-binary-v1:'+source_id,
                source_records_sha256=records_hash, training_population_records=mapping['records'],
                predictor_weight_match=weights, qwen_population_records=len(frame), matched_scores=len(matched),
                omitted_records=omitted, mapping_version=rules['version'], raw_files=sources,
                benchmarks=by_benchmark, dimensions_by_split=dimensions,
                reference_quality_scores={d:dimensions['train'][d]['score'] for d in LABELS},
                scale='empirical binary success fraction, 0..1; record-weighted within category-mapped tasks',
                reference_split='project train only; validation and test reported separately',
                deployment_match='historical Qwen3-8B; local Q4_K_M non-thinking is not separately benchmarked',
                caveats=['Category proxies follow the predictor dataset mapping.',
                         'ArenaHard judge metrics are excluded from binary success aggregation.',
                         'Missing dimensions remain null.',
                         'Historical benchmark reference is not a calibrated probability for an arbitrary task.',
                         'Local quantization and thinking settings require independent deployment calibration.'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw-root',type=Path,required=True)
    p.add_argument('--data-dir',type=Path,required=True)
    p.add_argument('--deployed-weights',type=Path)
    p.add_argument('--trained-weights',type=Path)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    report=build(args.raw_root,args.data_dir/'records.parquet',args.data_dir/'mapping_report.json',
                 args.data_dir/'mapping_rules.json',args.deployed_weights,args.trained_weights)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('qwen_population_records','matched_scores','reference_quality_scores')},indent=2))


if __name__=='__main__':
    main()
