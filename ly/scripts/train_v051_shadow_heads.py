"""Optional RESEARCH-ONLY single-dimension TF-IDF shadow training.

Uses v051_shadow_train_<dimension>.csv exported by prepare_v051_integrated_data.
Freezes a separate *new shadow baseline*, never rewrites V5/C/Best8/Hybrid.
The dev split is on original train/external groups and is NOT independent Gold.
Only target_dimension is supervised; other seven dimensions are unobserved.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,sys
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from ly.src.task_decomposer.v051_annotation_pipeline import RARE_DIMS, digest_file


def train_one(file:Path,out_dir:Path,dim:str,seed:int=42):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.metrics import precision_recall_fscore_support
    import joblib

    with file.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    if not rows or set(r['target_dimension'] for r in rows)!={dim}:
        raise ValueError(f'invalid/missing label file for {dim}')
    if any(r['origin_split'] not in ('train','external') or r['not_gold']!='1' for r in rows):
        raise ValueError('non-train origins or falsely certified Gold in shadow training')
    if len({r['sample_id'] for r in rows})!=len(rows):
        raise ValueError('duplicate sample_id in shadow training')
    text=[(r.get('context') or '')+'\nUSER:\n'+r['text'] for r in rows]
    y=[int(r['label']) for r in rows]
    if min(Counter(y).values())<8 or len(set(y))!=2:
        raise ValueError('shadow model requires >=8 positives and >=8 negatives')
    # Stable GROUP-BASED dev partition, no random row-level conversation leakage.
    groups={r['group_id'] or r['sample_id'] for r in rows}
    hashed=sorted(groups,key=lambda g: hashlib.sha256(f'{seed}:{g}'.encode()).hexdigest())
    test_groups=set(hashed[:max(1,int(.2*len(hashed)))])
    tr=[i for i,r in enumerate(rows) if (r['group_id'] or r['sample_id']) not in test_groups]
    val=[i for i,r in enumerate(rows) if (r['group_id'] or r['sample_id']) in test_groups]
    if len(set(y[i] for i in tr))!=2 or len(set(y[i] for i in val))!=2:
        raise ValueError('not enough positive/negative data in group-based research dev split')
    def fresh():
        return Pipeline([
            ('tfidf',TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),max_features=24000,
                                     min_df=2,sublinear_tf=True)),
            ('classifier',LogisticRegression(max_iter=500,class_weight='balanced',solver='liblinear',random_state=seed)),
        ])
    model=fresh();model.fit([text[i] for i in tr],[y[i] for i in tr]);pred=model.predict([text[i] for i in val])
    precision,recall,f1,_=precision_recall_fscore_support([y[i] for i in val],pred,
                                                           average='binary',zero_division=0)
    final=fresh();final.fit(text,y)
    out_dir.mkdir(parents=True,exist_ok=True)
    model_file=out_dir / f'v051_shadow_{dim}_RESEARCH_ONLY.joblib'
    joblib.dump({'pipeline':final,'dimension':dim,
                 'label_policy':'v0.5.1','source_sha256':digest_file(file),
                 'status':'SHADOW_RESEARCH_ONLY_USER_ACCEPTED_PROVISIONAL_NOT_GOLD'},model_file)
    return {'dimension':dim,'rows':len(rows),'positive':sum(y),'negative':len(y)-sum(y),
            'dev_group_count':len(test_groups),'dev_support_positive':sum(y[i] for i in val),
            'dev_support_negative':len(val)-sum(y[i] for i in val),
            'dev_precision':float(precision),'dev_recall':float(recall),'dev_f1':float(f1),
            'metric_status':'INTERNAL_DEV_ON_PROVISIONAL_LABELS_NOT_BLIND_GOLD',
            'artifact':model_file.name,'artifact_sha256':digest_file(model_file)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-dir',type=Path,default=ROOT/'ly/data/annotations/v051/exports')
    p.add_argument('--out-dir',type=Path,default=ROOT/'ly/experiments/v051_rare3_shadow')
    p.add_argument('--dimensions',nargs='+',choices=RARE_DIMS,default=list(RARE_DIMS))
    p.add_argument('--seed',type=int,default=42)
    args=p.parse_args()
    reports=[]
    for dim in args.dimensions:
        reports.append(train_one(args.input_dir/f'v051_shadow_train_{dim}.csv',args.out_dir,dim,args.seed))
    result={'status':'RESEARCH_ONLY_DO_NOT_REPLACE_FROZEN_FOUR_BACKENDS',
            'model_selection_performed':False,'models':reports}
    (args.out_dir/'shadow_training_metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
