"""Build a no-API historical routing cohort from the existing predictor split."""
import argparse
from collections import defaultdict
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sys
from model_evaluation.build_dataset_quality import record_key, sha256

NAMES=('Llama-3.1-8B-Instruct','Qwen3-8B','DeepSeek-R1-Distill-Qwen-7B',
       'DeepHermes-3-Llama-3-8B-Preview','gemma-2-9b-it')
DATASETS=('humaneval','mbpp','math500','aime')


def question_key(dataset, original):
    normalized=' '.join(original.split()).casefold()
    return dataset+':'+hashlib.sha256(normalized.encode()).hexdigest()


def build(raw_root, data_dir, *, minimum_quality=.5, sample_count=32, predictor=None):
    import numpy as np
    import pandas as pd
    mapping=json.loads((data_dir/'mapping_report.json').read_text())
    rules=json.loads((data_dir/'mapping_rules.json').read_text())
    population_hash=sha256(data_dir/'records.parquet')
    if population_hash!=mapping['records_sha256']:
        raise ValueError('Predictor population hash mismatch')
    frame=pd.read_parquet(data_dir/'records.parquet')
    if len(frame)!=mapping['records'] or frame['split'].value_counts().to_dict()!=mapping['split_counts']:
        raise ValueError('Predictor split mismatch')
    selected=frame[frame.source.eq('llmrouterbench') & frame.model_id.isin([n.casefold() for n in NAMES]) & frame.dataset.isin(DATASETS)]
    raw, conflicts, sources={},set(),[]
    for name in NAMES:
        for dataset in DATASETS:
            for path in sorted(raw_root.glob(dataset+'/*/'+name+'/*.json')):
                doc=json.loads(path.read_text())
                if doc.get('model_name')!=name or doc.get('demo') is True:
                    continue
                sources.append(dict(path=path.relative_to(raw_root).as_posix(),sha256=sha256(path)))
                for rec in doc['records']:
                    score,cost=rec.get('score'),rec.get('cost')
                    if score not in (0,1) or type(score) not in (int,float) or type(cost) not in (int,float) or not math.isfinite(cost) or cost<0:
                        continue
                    if not isinstance(rec.get('prompt'),str) or not isinstance(rec.get('origin_query'),str):
                        continue
                    if not rec.get('prompt_tokens') or not rec.get('completion_tokens'):continue
                    key=(name.casefold(),*record_key(dataset,rec['prompt'],rec['origin_query'],rec['prompt_tokens'],rec['completion_tokens']))
                    value=dict(score=float(score),cost=float(cost))
                    if key in raw and raw[key]!=value:conflicts.add(key)
                    raw[key]=value
    grouped=defaultdict(dict);bad_groups=set();splits=defaultdict(set)
    for row in selected.itertuples(index=False):
        key=(row.model_id,*record_key(row.dataset,row.prompt,row.original_query,row.input_tokens,row.output_tokens))
        if key not in raw or key in conflicts:continue
        qid=question_key(row.dataset,row.original_query)
        dims=rules['categories']['llmrouterbench'][row.dataset]
        if set(row.dimensions)!=set(dims):raise ValueError('Category mapping mismatch')
        value=dict(model_id=row.model_id,dataset=row.dataset,prompt=row.prompt,original=row.original_query,
            split=row.split,dimensions=dims,dimension_mask=list(row.dimension_mask),input_tokens=int(row.input_tokens),output_tokens=int(row.output_tokens),**raw[key])
        if row.model_id in grouped[qid] and grouped[qid][row.model_id]!=value:bad_groups.add(qid)
        grouped[qid][row.model_id]=value;splits[qid].add(row.split)
    if any(len(v)>1 for v in splits.values()):raise ValueError('Original question leakage across splits')
    # Keep only models with real non-demo records and positive historical bills.
    mids=[n.casefold() for n in NAMES if any(n.casefold() in g for g in grouped.values())]
    groups={qid:g for qid,g in grouped.items() if qid not in bad_groups and set(g)==set(mids)}
    if len(mids)<3 or not groups:raise ValueError('Need at least three exact-matched historical models')
    provenance=dict(population_sha256=population_hash,mapping_version=rules['version'],raw_files=sources,
                    model_ids=mids,datasets=list(DATASETS),quality_reference='common_questions_project_train_only')
    source='offline-common-train-v1:'+hashlib.sha256(json.dumps(provenance,sort_keys=True).encode()).hexdigest()
    models,stats=[],{}
    for mid in mids:
        train=[g[mid] for g in groups.values() if g[mid]['split']=='train']
        if not train:raise ValueError('Empty common training cohort')
        x=np.array([[r['input_tokens']/1e6,r['output_tokens']/1e6] for r in train])
        y=np.array([r['cost'] for r in train]);rates,_,rank,_=np.linalg.lstsq(x,y,rcond=None)
        residual=float(np.max(np.abs(x@rates-y)))
        if rank!=2 or min(rates)<0 or max(rates)==0 or residual>1e-8:
            raise ValueError('Historical price is not identifiable and consistent: '+mid)
        quality={d:sum(r['score'] for r in train if d in r['dimensions'])/sum(d in r['dimensions'] for r in train)
                 for d in sorted({d for r in train for d in r['dimensions']})}
        models.append(dict(model_id=mid,provider='offline_history_only',callable=True,input_modalities=['text'],
            context_window_tokens=131072,supports_tools=False,pricing=dict(input_usd_per_1m=float(rates[0]),output_usd_per_1m=float(rates[1])),
            quality_scores=quality,quality_source=source,price_date='historical_archive_snapshot'))
        stats[mid]=dict(train_records=len(train),price_fit_max_absolute_error_usd=residual,
            input_tokens_per_character=sum(r['input_tokens'] for r in train)/sum(len(r['prompt']) for r in train),
            output_tokens_mean=sum(r['output_tokens'] for r in train)/len(train),quality_scores=quality)
    tests=sorted([(qid,g) for qid,g in groups.items() if next(iter(g.values()))['split']=='test'])
    # Deterministic balanced display sample; never rank/filter by test success.
    by_dataset={d:[(q,g) for q,g in tests if next(iter(g.values()))['dataset']==d] for d in DATASETS}
    chosen=[]
    for i in range(max((len(v) for v in by_dataset.values()),default=0)):
        for dataset in DATASETS:
            if i<len(by_dataset[dataset]) and len(chosen)<sample_count:chosen.append(by_dataset[dataset][i])
    samples=[]
    for qid,group in chosen:
        first=group[mids[0]];text=first['prompt'];dims=first['dimensions']
        estimates=predictor.predict(text,mids,dimensions=dims,label_source='dataset_proxy',dimension_mask=first['dimension_mask']) if predictor else None
        rows=[dict(subtask_id='DIRECT',model_id=mid,
            input_tokens_est=max(1,math.ceil(len(text)*stats[mid]['input_tokens_per_character'])),
            output_tokens_est=estimates[mid] if estimates else math.ceil(stats[mid]['output_tokens_mean'])) for mid in mids]
        samples.append(dict(sample_id=qid,dataset=first['dataset'],prompt=text,dimensions=dims,
            predictions=rows,outcomes={mid:{k:group[mid][k] for k in ('score','cost','input_tokens','output_tokens')} for mid in mids}))
    simulated_prompt='Write Python code for compound interest, then calculate 100 compounded at 10% for two periods.'
    task=lambda sid,text,dims,deps:dict(subtask_id=sid,instruction=text,dimensions=dims,depends_on=deps,
        input_refs=['original_prompt']+[d+'.output' for d in deps],output_type='text')
    plan=dict(schema_version='1.0',request_id='offline-simulation',
        direct_task=task('DIRECT',simulated_prompt,['coding','math'],[]),
        subtasks=[task('T1','Write a Python function for compound interest.',['coding'],[]),
                  task('T2','Use T1 to calculate 100 at 10% compounded for two periods.',['math'],['T1'])])
    simulated_predictions=[]
    for task_row in [plan['direct_task']]+plan['subtasks']:
        text=task_row['instruction']
        estimates=predictor.predict(text,mids,dimensions=task_row['dimensions'],label_source='dataset_proxy',dimension_mask=task_row['dimensions']) if predictor else None
        simulated_predictions.extend(dict(subtask_id=task_row['subtask_id'],model_id=mid,
            input_tokens_est=max(1,math.ceil(len(text)*stats[mid]['input_tokens_per_character'])),
            output_tokens_est=estimates[mid] if estimates else math.ceil(stats[mid]['output_tokens_mean'])) for mid in mids)
    return dict(offline_bundle_version='1.0',quality_source=source,quality_mode='bottleneck_0_1',
        minimum_quality=minimum_quality,minimum_quality_basis='explicit experimental floor; not calibrated answer accuracy',
        provenance=provenance,models=models,training_statistics=stats,
        split_counts={s:sum(next(iter(g.values()))['split']==s for g in groups.values()) for s in ('train','valid','test')},
        predictor_version=getattr(predictor,'predictor_version','project_train_output_mean_v1'),
        input_estimator='training_tokens_per_character_v1_approximate',
        samples=samples,simulations=[dict(sample_id='simulated-compound-code',prompt=simulated_prompt,
             task_plan=plan,predictions=simulated_predictions)],inference_api_calls=0,
        pricing_basis='nonnegative two-rate fit of project-train historical bills; verified residual <= 1e-8 USD; not current vendor prices',
        availability_basis='offline allocatable flag only; these models are not deployed or callable as LLMs',
        context_basis='131072 token simulation ceiling; not a verified deployment context window',
        limitations=['Original benchmark generation settings may differ from UI simulation constraints.',
                    'Only Direct has matching historical outcomes. New Split outputs are not replayed.',
                    'Quality uses training data only; held-out actual scores are used after selection.',
                    'Shared original question coverage is required across all models.',
                    'Selected test sample is a bounded display evaluation, not a full benchmark.'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-root',required=True,type=Path);parser.add_argument('--data-dir',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path);parser.add_argument('--minimum-quality',type=float,default=.5)
    parser.add_argument('--samples',type=int,default=32);parser.add_argument('--llc-root',type=Path)
    args=parser.parse_args()
    if not 0<=args.minimum_quality<=1 or not 1<=args.samples<=200:parser.error('Invalid floor or sample count')
    predictor=None
    if args.llc_root:
        sys.path.insert(0,str(args.llc_root));from deep_learning.pipeline import PredictionPipeline
        predictor=PredictionPipeline.load(mode='ml',device='cpu').predictor
    bundle=build(args.raw_root,args.data_dir,minimum_quality=args.minimum_quality,sample_count=args.samples,predictor=predictor)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(bundle,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps(dict(models=len(bundle['models']),samples=len(bundle['samples']),split_counts=bundle['split_counts'],predictor=bundle['predictor_version'])))


if __name__=='__main__':main()
