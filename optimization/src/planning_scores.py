"""Explicit course-project heuristics, separate from immutable measured evidence.

Known common-cohort observations stay unchanged. For absent dimensions, prefer
a published percentage as a heuristic (not a calibrated cross-benchmark score),
then measured nearest peers in the four common historical dimensions, then the
same model's historical mean. Never use an imputed peer as another peer's label.
Capability exclusions, prices and provider callability remain independent.
"""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

from model_evaluation.src.model_catalog.official_evidence import DIMENSIONS, load_official_eight_dimension_evidence, _url

ANCHORS=('coding','knowledge','math','reasoning')
METRICS={
    'agents':('bfcl','tau2','tau-bench','tau bench','swe-bench','terminal-bench'),
    'instruction_following':('ifeval','ifbench','multiif','instruction'),
    'multilingual':('multiif','global-mmlu','global mmlu','mmmlu','mgsm','belebele','mmlu','wmt','eclektic'),
    'multimodal':('mmmu','mathvista','mmbench','video'),
}


def valid(value):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=1


def priced(model):
    return all(type(model.get(k)) in (int,float) and math.isfinite(model[k]) and model[k]>=0
               for k in ('input_usd_per_1m','output_usd_per_1m'))


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()).hexdigest()


def benchmark_proxy(dimension,entry):
    """Fixed metric preference; unknown reasoning settings take the lower value."""
    priorities=METRICS.get(dimension,())
    candidates=[]
    for metric in entry.get('benchmarks') or []:
        value=metric.get('value')
        name=str(metric.get('benchmark','')).lower()
        if metric.get('planning_proxy_eligible') is False or any(token in name for token in ('improvement','hallucination rate','error rate','win rate','delta','relative gain')):
            continue
        if metric.get('unit')!='percent' or type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=100:
            continue
        rank=next((i for i,prefix in enumerate(priorities) if prefix in name),len(priorities))
        candidates.append((rank,value,str(metric.get('benchmark','')),metric))
    if not candidates:return None
    chosen=min(candidates,key=lambda row:row[:3])[3]
    return chosen['value']/100,dict(method='published_benchmark_proxy',benchmark=chosen['benchmark'],
        raw_value=chosen['value'],raw_unit='percent',source_url=chosen.get('source_url'),
        note='Native percent used as an explicitly heuristic planning input; not calibrated cross-benchmark quality.')


def enrich_planning_models(models,evidence):
    """Return copied model views; keep frozen registry bytes and all raw scores."""
    result=deepcopy(models)
    eligible=[m for m in result if priced(m)]
    if set(evidence)!=set(m['model_id'] for m in eligible):
        raise ValueError('Web evidence must cover exactly the priced planning candidates')
    initial={};unsupported={}
    for model in eligible:
        mid=model['model_id'];row=evidence[mid]
        if set(row.get('dimensions',{}))!=set(DIMENSIONS):raise ValueError('Incomplete evidence dimension schema')
        identity=row.get('identity_verified',True) is True
        caps=row.get('capabilities') or {}
        if identity and caps:
            _url(caps.get('source_url'))
            if 'supports_tools' in caps and caps['supports_tools'] is not None:
                if type(caps['supports_tools']) is not bool:raise ValueError('Invalid tool capability')
                model['supports_tools']=caps['supports_tools']
            if caps.get('input_modalities') is not None:
                modalities=caps['input_modalities']
                if not isinstance(modalities,list) or not modalities or any(d not in ('text','image','audio','video') for d in modalities):
                    raise ValueError('Invalid input modalities')
                model['input_modalities']=deepcopy(modalities)
            window=caps.get('context_window_tokens')
            if window is not None:
                if type(window) is not int or window<=0:raise ValueError('Invalid context window')
                model.update(context_window_tokens=window,context_capacity_verified=True,context_capacity_basis='source_documented_exact_model')
            model['capability_provenance']=deepcopy(caps)
        if identity:model['official_dimension_evidence']=deepcopy(row['dimensions'])
        history=model.get('historical_quality_by_dimension') or {}
        if not all(valid(history.get(d)) for d in ANCHORS):
            raise ValueError('Proxy completion requires all four measured historical anchor dimensions')
        scores={};methods={};blocked=[]
        for dim in DIMENSIONS:
            item=row['dimensions'][dim]
            impossible=(identity and item.get('status')=='officially_unsupported_capability')
            impossible=impossible or (dim=='agents' and model.get('supports_tools') is False)
            if impossible:blocked.append(dim);continue
            if valid(history.get(dim)):
                scores[dim]=history[dim];methods[dim]={'method':'historical_observation'}
            elif identity:
                observed=benchmark_proxy(dim,item)
                if observed:scores[dim],methods[dim]=observed
        initial[mid]=(scores,methods);unsupported[mid]=blocked
    protocol='course-planning-proxy-v1:'+fingerprint(dict(policy='fixed_metric_then_nearest3_inverse_distance_then_own_mean',
        evidence=evidence,anchors={m['model_id']:m['historical_quality_by_dimension'] for m in eligible}))
    for model in eligible:
        mid=model['model_id'];history=model['historical_quality_by_dimension']
        scores,methods=deepcopy(initial[mid])
        for dim in DIMENSIONS:
            if dim in scores or dim in unsupported[mid]:continue
            peers=[]
            for other in eligible:
                oid=other['model_id']
                if oid==mid or dim not in initial[oid][0] or dim in unsupported[oid]:continue
                distance=math.sqrt(sum((history[d]-other['historical_quality_by_dimension'][d])**2 for d in ANCHORS))
                peers.append((distance,oid,initial[oid][0][dim]))
            peers.sort();nearest=[p for p in peers if p[0]<=1e-12] or peers[:3]
            if nearest:
                weights=[1 if p[0]<=1e-12 else 1/p[0] for p in nearest]
                scores[dim]=sum(p[2]*w for p,w in zip(nearest,weights))/sum(weights)
                methods[dim]=dict(method='nearest_model_proxy',donor_model_ids=[p[1] for p in nearest],
                    donor_distances=[p[0] for p in nearest],distance_dimensions=list(ANCHORS))
            else:
                scores[dim]=sum(history[d] for d in ANCHORS)/len(ANCHORS)
                methods[dim]=dict(method='within_model_proxy',anchor_dimensions=list(ANCHORS))
        model['planning_score_profile']=dict(protocol=protocol,scores=scores,methods=methods,
            estimated_dimensions=[d for d in scores if methods[d]['method']!='historical_observation'],
            unsupported_dimensions=unsupported[mid],is_heuristic=True,
            not_final_answer_accuracy=True,display_sources=False)
    return result


def load_planning_score_models(models,path):
    path=Path(path)
    if not path.is_file():return models
    evidence=load_official_eight_dimension_evidence(path,model_ids=[m['model_id'] for m in models if priced(m)])
    return enrich_planning_models(models,evidence)
