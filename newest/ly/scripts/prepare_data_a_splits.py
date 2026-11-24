"""Reproducible grouped Data A splits from uploaded reviewed + pooled Parquet.

REQUIRES pandas + pyarrow in the target runtime. Uses human-reviewed data
for development valid/test (NOT an independent blind test of historical V5).

Never train on pending reviews or re-label weak records as human-reviewed.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import pandas as pd

DIMENSIONS=("agents","coding","reasoning","knowledge","math","multilingual","multimodal","instruction_following")


def _key(value) -> str:
    return " ".join(str(value).casefold().split()) if pd.notna(value) else ""


def _stable_score(value:str,seed:int=42) -> str:
    return hashlib.sha256(f"{seed}:{value}".encode("utf8")).hexdigest()


def _group_map(frame:pd.DataFrame) -> list[int]:
    """Union conversation/group keys and identical normalized prompt texts."""
    parents=list(range(len(frame)))
    def find(i):
        while parents[i]!=i:
            parents[i]=parents[parents[i]];i=parents[i]
        return i
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b:parents[max(a,b)]=min(a,b)
    seen={}
    for pos,row in enumerate(frame.itertuples(index=False)):
        data=row._asdict()
        for col in ('group_key','conversation_id'):
            val=_key(data.get(col))
            if val:
                key=(col,val)
                if key in seen:union(seen[key],pos)
                else:seen[key]=pos
        for col in ('normalized_query','current_message'):
            val=_key(data.get(col))
            if val:
                key=('prompt_text',val)
                if key in seen:union(seen[key],pos)
                else:seen[key]=pos
    return [find(i) for i in range(len(frame))]


def split_data_a_frame(pooled:pd.DataFrame, reviewed:pd.DataFrame, seed:int=42):
    """Return three DataFrames and audit summary; no external model or F1 used."""
    required={'sample_id','context','current_message',*DIMENSIONS}
    for name,frame in [('pool',pooled),('reviewed',reviewed)]:
        absent=required-set(frame.columns)
        if absent:raise ValueError(f'{name} missing fields: {sorted(absent)}')
        if frame['sample_id'].isna().any() or frame['sample_id'].duplicated().any():
            raise ValueError(f'{name} sample_id cannot be null/duplicated')
    reviewed_ids=set(reviewed['sample_id'])
    # Human-reviewed annotations take precedence for matching sample IDs.
    base=pooled[~pooled['sample_id'].isin(reviewed_ids)].copy()
    human=reviewed.copy()
    human['label_source']='human_reviewed'
    human['_human_evaluation']=True
    base['_human_evaluation']=False
    frame=pd.concat([base,human],ignore_index=True,sort=False)
    for dim in DIMENSIONS:
        frame[dim]=pd.to_numeric(frame[dim],errors='coerce')
    valid_labels=frame[list(DIMENSIONS)].isin([0,1]).all(axis=1)
    dropped=int((~valid_labels).sum())
    frame=frame.loc[valid_labels].copy().reset_index(drop=True)
    # Grouping prevents whole conversation or identical prompt crossing splits.
    groups=_group_map(frame)
    frame['_group']=groups
    reviewed_groups=set(frame.loc[frame['_human_evaluation'],'_group'])
    if len(reviewed_groups)<2:
        raise ValueError('need >=2 reviewed groups for valid and test')
    # Only reviewed rows in evaluation sets. Same-group weak labels are excluded
    # from training to prevent leakage.
    shuffled=sorted(reviewed_groups,key=lambda g:_stable_score(str(g),seed))
    cutoff=max(1,len(shuffled)//2)
    valid_groups=set(shuffled[:cutoff]);test_groups=set(shuffled[cutoff:])
    if not test_groups:raise ValueError('reviewed test split is empty')
    train=frame.loc[~frame['_group'].isin(reviewed_groups)].copy()
    valid=frame.loc[frame['_group'].isin(valid_groups) & frame['_human_evaluation']].copy()
    test=frame.loc[frame['_group'].isin(test_groups) & frame['_human_evaluation']].copy()
    if any(len(item)==0 for item in (train,valid,test)):
        raise ValueError('train/valid/test cannot be empty')
    assert not (set(train['_group']) & set(valid['_group']))
    assert not (set(train['_group']) & set(test['_group']))
    assert not (set(valid['_group']) & set(test['_group']))
    report={'seed':seed,'rows_input_pool':int(len(pooled)),
        'rows_input_reviewed':int(len(reviewed)),'rows_with_invalid_or_pending_labels':dropped,
        'train':int(len(train)),'valid_human':int(len(valid)),'test_human':int(len(test)),
        'reviewed_groups':len(reviewed_groups),'excluded_unreviewed_from_reviewed_groups':int(
            len(frame.loc[frame['_group'].isin(reviewed_groups)&~frame['_human_evaluation']])),
        'model_training_quality':'WEAK_AND_REVIEWED; NOT INDEPENDENT_BLIND',
        'per_label_support':{name:{dim:int(part[dim].sum()) for dim in DIMENSIONS}
            for name,part in [('train',train),('valid',valid),('test',test)]}}
    for name,part in [('valid',valid),('test',test)]:
        missing=[d for d,c in report['per_label_support'][name].items() if c==0]
        if missing:report[f'{name}_labels_without_positive_examples']=missing
    ignored={'_group','_human_evaluation'}
    return (train.drop(columns=list(ignored)),valid.drop(columns=list(ignored)),
            test.drop(columns=list(ignored))),report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pooled',type=Path,default=Path('ly/data/annotations/dataA_pooled_with_external.parquet'))
    parser.add_argument('--reviewed',type=Path,default=Path('ly/data/annotations/dataA_reviewed.parquet'))
    parser.add_argument('--out-dir',type=Path,default=Path('ly/data/splits'))
    parser.add_argument('--seed',type=int,default=42)
    args=parser.parse_args()
    pooled=pd.read_parquet(args.pooled)
    reviewed=pd.read_parquet(args.reviewed)
    (train,valid,test),report=split_data_a_frame(pooled,reviewed,args.seed)
    args.out_dir.mkdir(parents=True,exist_ok=True)
    for name,part in [('train',train),('valid',valid),('test',test)]:
        part.to_parquet(args.out_dir/f'dataA_{name}.parquet',index=False)
    (args.out_dir/'split_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print('WARNING: reviewed validation/test are NOT independently blinded for the historic V5 model')

if __name__=='__main__':main()
