"""Audited train-only registry for the historical predictor's exact model IDs.

Absent rates and true context limits remain null. Archive billing fits are
historical observations, never current vendor quotations. The optional empirical
length limit is an explicitly provisional research constraint, not a provider
context-window claim. No benchmark score is relabeled LiveBench or YJR lower80.
"""
from collections import defaultdict
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path


def sha256(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def finite(value):
    return type(value) in (int,float) and math.isfinite(value)


def fit_historical_rates(rows,*,tolerance=1e-8):
    """Two columns, no intercept, rank two, nonnegative and residual verified."""
    import numpy as np
    missing=dict(status='PRICE_UNAVAILABLE',input_usd_per_1m=None,output_usd_per_1m=None,
                 train_records=len(rows),rank=None,max_absolute_residual_usd=None)
    if len(rows)<2:return dict(missing,reason='INSUFFICIENT_BILLED_TRAIN_RECORDS')
    if any(not all(finite(v) for v in row) or min(row)<0 for row in rows):
        return dict(missing,reason='INVALID_HISTORICAL_BILL')
    x=np.asarray([[a/1e6,b/1e6] for a,b,_ in rows],dtype=np.float64)
    y=np.asarray([v for _,_,v in rows],dtype=np.float64)
    rates,_,rank,_=np.linalg.lstsq(x,y,rcond=None)
    residual=float(np.max(np.abs(x@rates-y)))
    evidence=dict(missing,rank=int(rank),max_absolute_residual_usd=residual)
    if rank!=2:return dict(evidence,reason='BILLING_RATES_NOT_IDENTIFIABLE')
    if not np.isfinite(rates).all() or min(rates)<0:
        return dict(evidence,reason='NEGATIVE_OR_INVALID_FITTED_RATE')
    if residual>tolerance:return dict(evidence,reason='INCONSISTENT_BILLING_RATES')
    if max(rates)==0:return dict(evidence,reason='ALL_ZERO_BILLS_NOT_A_QUOTATION')
    return dict(evidence,status='historical_billing_fit',input_usd_per_1m=float(rates[0]),
                output_usd_per_1m=float(rates[1]),residual_tolerance_usd=tolerance,
                pricing_scope='historical_train_archive_only_not_current_provider_price')


def historical_price_evidence(rows):
    """Fit whole documented source cohorts when pooled billing is heterogeneous.

    No row trimming: every available bill in a source-file training cohort is
    included. Select the largest independently verified cohort deterministically,
    disclosing every competing fit and the failed pooled fit. The selected rate
    is explicitly scoped to that historical regime, not all historical traffic.
    """
    billed=[r for r in rows if r.get('cost') is not None]
    pooled=fit_historical_rates([(r['input_tokens'],r['output_tokens'],r['cost']) for r in billed])
    if pooled['status']=='historical_billing_fit':return pooled
    groups=defaultdict(list)
    for r in billed:
        if r.get('source_file') and r.get('source_file_sha256'):
            groups[(r['source_file'],r['source_file_sha256'],r.get('dataset'))].append(r)
    regimes=[]
    for (path,digest,dataset),items in sorted(groups.items()):
        fit=fit_historical_rates([(r['input_tokens'],r['output_tokens'],r['cost']) for r in items])
        regimes.append(dict(fit,source_file=path,source_file_sha256=digest,dataset=dataset))
    valid=[r for r in regimes if r['status']=='historical_billing_fit']
    if not valid:return dict(pooled,pooled_fit=pooled,candidate_billing_regimes=regimes)
    selected=min(valid,key=lambda r:(-r['train_records'],r['source_file'],r['source_file_sha256']))
    return dict(selected,pooled_fit=pooled,candidate_billing_regimes=regimes,
        selected_billing_regime={k:selected[k] for k in ('source_file','source_file_sha256','dataset','train_records')},
        multiple_historical_regimes=True,
        regime_selection_policy='largest_whole_verified_source_file_train_cohort_then_source_path',
        pricing_scope='selected_whole_source_file_historical_regime_not_all_training_records',
        price_exact_for_all_requests=False)


def binary_cohort_keys(rows):
    """Never manufacture binary metrics by retaining only extreme scores."""
    values=defaultdict(set)
    for r in rows:
        if r.get('score') is not None:
            values[(r['source'],r['dataset'],r['metric'])].add(r['score'])
    return {k for k,v in values.items() if v and v<={0,1} and not str(k[1]).startswith('arena')}


def make_registry_model(catalog,train_rows,matched_rows,*,billing_rows=None):
    price=historical_price_evidence(matched_rows if billing_rows is None else billing_rows)
    chars=sum(len(r['prompt']) for r in train_rows)
    ratio=sum(r['input_tokens'] for r in train_rows)/chars if chars else None
    observed=max((r['input_tokens']+r['output_tokens'] for r in train_rows),default=None)
    return dict(model_id=catalog['model_id'],display_name=catalog.get('display_name',catalog['model_id']),
        provider='historical_archive',callable=False,source='exact_predictor_training_population',
        pools=list(catalog.get('pools') or []),
        input_usd_per_1m=price['input_usd_per_1m'],output_usd_per_1m=price['output_usd_per_1m'],
        price_date='historical_archive_snapshot',price_basis='rank2_nonnegative_residual_verified_train_billing_fit',
        historical_price_evidence=price,context_window_tokens=None,
        observed_context_tokens=observed,
        context_capacity_basis='observed_train_input_plus_output_lower_bound' if observed is not None else None,
        context_capacity_verified=False,context_constraint_is_empirical=True,
        input_modalities=['text'] if train_rows else None,supports_tools=None,
        capability_basis='observed_text_prompt_records_only' if train_rows else None,
        quality_scores={},minimum_quality={},quality_source=None,quality_evidence_verified=False,
        historical_quality_observations=[],historical_quality_by_dimension={},historical_quality_protocol=None,
        independent_dimension_evidence={},independent_evidence_protocol=None,
        input_tokens_per_character=ratio,input_estimator='model_specific_project_train_ratio_approximate',
        input_estimator_train_records=len(train_rows),input_estimator_is_exact_tokenizer=False)


def _key(model_id,dataset,prompt,original,inputs,outputs):
    return fingerprint([model_id,dataset,prompt.strip(),original.strip(),int(inputs),int(outputs)])


def build_registry(raw_root,data_dir,catalog_path,*,capability_path=None,xroute_root=None):
    """Join original source rows by exact identities, text and observed tokens."""
    import pandas as pd
    raw_root,data_dir,catalog_path=Path(raw_root),Path(data_dir),Path(catalog_path)
    mapping=json.loads((data_dir/'mapping_report.json').read_text(encoding='utf-8'))
    rules_path=data_dir/'mapping_rules.json';rules=json.loads(rules_path.read_text(encoding='utf-8'))
    population=data_dir/'records.parquet';population_hash=sha256(population)
    if population_hash!=mapping.get('records_sha256'):raise ValueError('Normalized population SHA256 mismatch')
    if sha256(rules_path)!=mapping.get('rules_sha256'):raise ValueError('Mapping rules SHA256 mismatch')
    catalog=json.loads(catalog_path.read_text(encoding='utf-8'));mids=[r['model_id'] for r in catalog]
    if len(mids)!=50 or len(set(mids))!=50:raise ValueError('Registry requires exactly 50 unique predictor IDs')
    frame=pd.read_parquet(population)
    if len(frame)!=mapping['records'] or frame['split'].value_counts().to_dict()!=mapping['split_counts']:
        raise ValueError('Normalized population split manifest mismatch')
    if set(frame.model_id)!=set(mids):raise ValueError('Catalog and normalized population IDs differ')
    # Audit leakage using original questions before filtering to train. Never
    # inspect held-out target values for estimation or model selection.
    split_by_question=defaultdict(set)
    for source,dataset,query,split in frame[['source','dataset','original_query','split']].itertuples(index=False,name=None):
        q=fingerprint([source,dataset,' '.join(str(query).split()).casefold()]);split_by_question[q].add(split)
    cross_split=sum(len(v)>1 for v in split_by_question.values())
    if cross_split:raise ValueError('Original question crosses frozen splits')
    train=frame[frame.split.eq('train')];del frame,split_by_question
    by_model=defaultdict(list);index={};raw_names=defaultdict(set);conflicts=set()
    for row in train.itertuples(index=False):
        dims=list(row.dimensions) if row.label_source=='dataset_proxy' else []
        expected=(rules.get('categories',{}).get(row.source,{}) or {}).get(row.dataset) or []
        if dims and set(dims)!=set(expected):raise ValueError('Frozen dimension mapping mismatch')
        record=dict(model_id=row.model_id,source=row.source,dataset=row.dataset,prompt=row.prompt,
                    original_query=row.original_query,input_tokens=int(row.input_tokens),output_tokens=int(row.output_tokens),
                    dimensions=dims,source_split=row.source_split)
        key=_key(row.model_id,row.dataset,row.prompt,row.original_query,row.input_tokens,row.output_tokens)
        if key in index and index[key]!=record:conflicts.add(key)
        index[key]=record;by_model[row.model_id].append(record);raw_names[str(row.raw_model_name)].add(row.model_id)
    del train
    if any(len(v)!=1 for v in raw_names.values()):raise ValueError('Ambiguous original model name mapping')
    exact_names={raw:next(iter(ids)) for raw,ids in raw_names.items()}
    matched={};source_files=[];duplicate_conflicts=set();raw_examined=0
    billing_by_model=defaultdict(list)
    for path in sorted(raw_root.rglob('*.json')):
        try:doc=json.loads(path.read_text(encoding='utf-8'))
        except (UnicodeError,json.JSONDecodeError):continue
        if not isinstance(doc,dict) or not isinstance(doc.get('records'),list) or doc.get('demo') is True:continue
        mid=exact_names.get(doc.get('model_name') or path.parent.name)
        if mid is None:continue
        dataset=doc.get('dataset_name') or path.parents[2].name;filehash=sha256(path);used=0
        for rec in doc['records']:
            raw_examined+=1
            if not isinstance(rec,dict) or not isinstance(rec.get('prompt'),str) or not isinstance(rec.get('origin_query'),str):continue
            inp,out=rec.get('prompt_tokens'),rec.get('completion_tokens')
            if type(inp) not in (int,float) or type(out) not in (int,float) or inp<0 or out<0:continue
            key=_key(mid,dataset,rec['prompt'],rec['origin_query'],inp,out)
            if key not in index:continue
            cost,score=rec.get('cost'),rec.get('score')
            score=float(score) if finite(score) else None
            cost=float(cost) if finite(cost) else None
            value=dict(index[key],cost=cost,score=score,metric='archive_record_score',source_file_sha256=filehash,
                       source_file=path.relative_to(raw_root).as_posix())
            # Price fits consume every matched source occurrence, including
            # repeated/conflicting bills. Global quality deduplication must
            # never trim a source-file billing cohort into apparent coherence.
            if cost is not None:
                billing_by_model[mid].append({k:value[k] for k in (
                    'input_tokens','output_tokens','cost','dataset','source_file','source_file_sha256')})
            used+=1
            if key in conflicts:continue
            # Quality/population observations remain deduplicated separately;
            # contradictory scores or bills exclude only that global view.
            if key in matched and (matched[key]['cost'],matched[key]['score'])!=(cost,score):duplicate_conflicts.add(key)
            else:matched[key]=value
        if used:source_files.append(dict(path=path.relative_to(raw_root).as_posix(),sha256=filehash,matched_train_rows=used))
    if xroute_root is not None:
        xroute_root=Path(xroute_root)
        for path in sorted(xroute_root.rglob('*.parquet')):
            native=pd.read_parquet(path)
            required={'task_name','query','model_name','input_tokens','output_tokens','performance','metric'}
            if not required<=set(native.columns):continue
            filehash=sha256(path);used=0
            for rec in native.itertuples(index=False):
                raw_examined+=1;mid=exact_names.get(str(rec.model_name).strip())
                if mid is None:continue
                prompt=rec.query.strip() if isinstance(rec.query,str) else json.dumps(rec.query,ensure_ascii=False,sort_keys=True)
                try:key=_key(mid,str(rec.task_name).strip(),prompt,prompt,rec.input_tokens,rec.output_tokens)
                except (ValueError,TypeError,OverflowError):continue
                if key not in index or key in conflicts or index[key]['source']!='xroutebench':continue
                score=rec.performance
                score=float(score) if isinstance(score,(int,float)) and math.isfinite(score) else None
                value=dict(index[key],cost=None,score=score,metric=str(rec.metric),source_file_sha256=filehash,
                           source_file='xroute/'+path.relative_to(xroute_root).as_posix())
                if key in matched and (matched[key]['score'],matched[key]['metric'])!=(score,value['metric']):duplicate_conflicts.add(key)
                else:matched[key]=value
                used+=1
            if used:source_files.append(dict(path='xroute/'+path.relative_to(xroute_root).as_posix(),sha256=filehash,matched_train_rows=used))
    for key in duplicate_conflicts:matched.pop(key,None)
    matches_by_model=defaultdict(list)
    for row in matched.values():matches_by_model[row['model_id']].append(row)
    models=[make_registry_model(c,by_model[c['model_id']],matches_by_model[c['model_id']],
                                billing_rows=billing_by_model[c['model_id']]) for c in catalog]
    for model in models:
        rows=matches_by_model[model['model_id']]
        model['historical_price_evidence']['source_file_sha256s']=sorted({r['source_file_sha256'] for r in billing_by_model[model['model_id']]})
        grouped=defaultdict(list)
        for r in rows:
            if r['score'] is not None:grouped[(r['source'],r['dataset'],r['metric'])].append(r)
        for (source,dataset,metric),items in sorted(grouped.items()):
            model['historical_quality_observations'].append(dict(source=source,dataset=dataset,metric=metric,
                native_score_mean=sum(r['score'] for r in items)/len(items),train_records=len(items),
                cohort_sha256=fingerprint(sorted(_key(r['model_id'],r['dataset'],r['prompt'],r['original_query'],r['input_tokens'],r['output_tokens']) for r in items)),
                source_file_sha256s=sorted({r['source_file_sha256'] for r in items}),
                scope='native_train_only_unmatched_cohort_not_cross_model_quality'))
    # Only exact common objective-binary questions across ALL priced models
    # enter one ranking protocol. Other native observations remain audit-only.
    priced={m['model_id'] for m in models if m['historical_price_evidence']['status']=='historical_billing_fit'}
    binary=binary_cohort_keys(matched.values())
    cohorts=defaultdict(dict);ambiguous=set()
    for r in matched.values():
        if r['model_id'] not in priced or (r['source'],r['dataset'],r['metric']) not in binary or r['score'] is None:continue
        q=fingerprint([r['source'],r['dataset'],r['original_query'].strip()])
        if r['model_id'] in cohorts[q] and cohorts[q][r['model_id']]['score']!=r['score']:ambiguous.add(q)
        cohorts[q][r['model_id']]=r
    common={q:g for q,g in cohorts.items() if q not in ambiguous and set(g)==priced}
    protocol='historical-common-train-binary-v1:'+fingerprint(dict(population_sha256=population_hash,
                 rules_sha256=sha256(rules_path),source_file_sha256s=sorted({r['source_file_sha256'] for g in common.values() for r in g.values()}),
                 models=sorted(priced),questions=sorted(common),aggregation='per_question_dimension_mean_bottleneck')) if common else None
    for m in models:
        if m['model_id'] not in priced or not common:continue
        rows=[g[m['model_id']] for g in common.values()];dims=sorted({d for r in rows for d in r['dimensions']})
        m['historical_quality_by_dimension']={d:sum(r['score'] for r in rows if d in r['dimensions'])/sum(d in r['dimensions'] for r in rows) for d in dims}
        m['historical_quality_protocol']=protocol;m['historical_common_cohort_questions']=len(common)
    capability_source=None
    if capability_path:
        capability_path=Path(capability_path);capability_source=dict(path=capability_path.name,sha256=sha256(capability_path))
        document=json.loads(capability_path.read_text(encoding='utf-8'))
        caps={r['model_id']:r for r in document['models']}
        if set(caps)-set(mids):raise ValueError('Capability document contains unknown model identities')
        for m in models:
            c=caps.get(m['model_id'])
            if not c:continue
            if not c.get('source_url') or not c.get('retrieved_at'):raise ValueError('Capability metadata requires source and date')
            for k in ('context_window_tokens','input_modalities','supports_tools'):
                if k in c:m[k]=deepcopy(c[k])
            m['capability_provenance']=deepcopy(c)
            if c.get('context_window_tokens') is not None:m.update(context_capacity_basis='source_documented_exact_model',context_capacity_verified=True)
    bundle=dict(registry_version='historical50-v1',models=models,
        provenance=dict(records_sha256=population_hash,rules_sha256=sha256(rules_path),catalog_sha256=sha256(catalog_path),
            mapping_report_sha256=sha256(data_dir/'mapping_report.json'),split_counts=mapping['split_counts'],
            estimation_split='train',source_files=source_files,capability_source=capability_source,
            matching='exact_model_dataset_prompt_original_query_input_output_sha256',raw_records_examined=raw_examined,
            matched_train_records=len(matched),conflicting_matches_excluded=len(duplicate_conflicts),
            matched_billing_train_observations=sum(len(rows) for rows in billing_by_model.values()),
            pricing_observation_policy='all_exact_train_matched_source_occurrences_before_quality_deduplication',
            common_priced_cohort_questions=len(common),frozen_split_leakage_questions=cross_split),
        missing_price_policy='exclude_from_optimizer_and_recommendations_keep_prediction_audit',
        limitations=['Historical bill fit does not establish current pricing.',
            'xRoute has no source billing field; its prices remain unavailable.',
            'Input-token estimates use train-only character ratios, not exact tokenizers.',
            'Observed input+output maximum is a provisional research bound, not the true context window.',
            'Raw native quality observations are not LiveBench or verified YJR scores.',
            'Common-cohort binary observations are research proxies, not final composed-answer accuracy.'])
    bundle['content_sha256']=fingerprint(bundle)
    return bundle


def load_historical_registry(path,*,catalog_path=None,expected_sha256=None):
    path=Path(path)
    if expected_sha256 and sha256(path)!=expected_sha256:raise ValueError('Historical registry file SHA256 mismatch')
    doc=json.loads(path.read_text(encoding='utf-8'));payload={k:v for k,v in doc.items() if k!='content_sha256'}
    if doc.get('content_sha256')!=fingerprint(payload):raise ValueError('Historical registry content SHA256 mismatch')
    models=doc.get('models') or [];ids=[m.get('model_id') for m in models]
    if len(ids)!=50 or len(set(ids))!=50:raise ValueError('Historical registry must preserve all 50 IDs')
    if catalog_path:
        expected=[r['model_id'] for r in json.loads(Path(catalog_path).read_text(encoding='utf-8'))]
        if set(ids)!=set(expected) or doc['provenance']['catalog_sha256']!=sha256(catalog_path):
            raise ValueError('Historical registry does not match predictor catalog')
    if doc.get('provenance',{}).get('estimation_split')!='train':raise ValueError('Historical registry is not train-only')
    for m in models:
        if m.get('callable') is not False:raise ValueError('Historical registry cannot enable provider execution')
        if not finite(m.get('input_tokens_per_character')) or m['input_tokens_per_character']<=0:
            raise ValueError('Missing model-specific training input estimator')
        if m.get('quality_evidence_verified') or m.get('independent_dimension_evidence'):
            raise ValueError('Archive observations cannot masquerade as certified or LiveBench scores')
        price=m.get('historical_price_evidence') or {}
        if price.get('status')=='historical_billing_fit':
            valid=(price.get('rank')==2 and finite(price.get('max_absolute_residual_usd'))
                   and 0<=price['max_absolute_residual_usd']<=1e-8)
            for key in ('input_usd_per_1m','output_usd_per_1m'):
                valid=valid and finite(m.get(key)) and m[key]>=0 and m[key]==price.get(key)
            if not valid:raise ValueError('Historical price evidence is inconsistent with registry rates')
        elif m.get('input_usd_per_1m') is not None or m.get('output_usd_per_1m') is not None:
            raise ValueError('Missing verified historical price evidence for configured rates')
    return models
