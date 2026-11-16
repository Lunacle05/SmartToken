"""Independent deterministic eight-dimensional scorer for *already frozen* long-form predictions.

No training, threshold search, or modification of predictions.  The user supplies
separate Gold only at scoring time. This is a research metric unless provenance
and dataset independence have been externally established.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,collections
from pathlib import Path
DIMENSIONS=("coding","math","reasoning","knowledge","multimodal","multilingual","agents","instruction_following")

def read_csv(path):
    with Path(path).open('r',encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def score(predictions, gold, expected_sha=None):
    if expected_sha and sha(predictions).lower()!=expected_sha.lower():raise ValueError('prediction snapshot SHA256 mismatch')
    pred=read_csv(predictions);gold_rows=read_csv(gold)
    if not pred or not gold_rows:raise ValueError('empty predictions or Gold')
    ids={r['sample_id'] for r in gold_rows}
    if len(ids)!=len(gold_rows):raise ValueError('duplicate Gold sample_id')
    y={r['sample_id']:r for r in gold_rows}
    for row in gold_rows:
        for d in DIMENSIONS:
            if row.get(d) not in ('0','1'):raise ValueError(f'invalid Gold for {row["sample_id"]} {d}')
    groups=collections.defaultdict(list)
    for row in pred:
        for k in ('sample_id','model_id','dimension','raw_score','threshold','prediction'):
            if k not in row:raise ValueError(f'prediction missing {k}')
        if row['dimension'] not in DIMENSIONS:raise ValueError('unknown dimension')
        s,t,p=float(row['raw_score']),float(row['threshold']),int(row['prediction'])
        if p!=int(s>=t):raise ValueError('prediction disagrees with score and threshold')
        groups[row['model_id']].append(row)
    result={}
    for m,records in groups.items():
        keys=[(r['sample_id'],r['dimension']) for r in records]
        if len(keys)!=len(set(keys)):raise ValueError(f'duplicate prediction key: {m}')
        if set(keys)!={(sid,d) for sid in ids for d in DIMENSIONS}:raise ValueError(f'missing/extra prediction key for {m}')
        bydim={}
        for d in DIMENSIONS:
            rows=[r for r in records if r['dimension']==d]
            tp=fp=fn=tn=0
            for r in rows:
                yp=int(y[r['sample_id']][d]);p=int(r['prediction'])
                if yp and p:tp+=1
                elif p:fp+=1
                elif yp:fn+=1
                else:tn+=1
            precision=tp/(tp+fp) if tp+fp else 0.0
            recall=tp/(tp+fn) if tp+fn else 0.0
            f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0
            bydim[d]={"precision":precision,"recall":recall,"f1":f1,"accuracy":(tp+tn)/len(rows),"tp":tp,"fp":fp,"fn":fn,"tn":tn,"positive_support":tp+fn,"negative_support":tn+fp}
        per_id=collections.defaultdict(dict)
        for r in records:per_id[r['sample_id']][r['dimension']]=int(r['prediction'])
        exact=sum(all(per_id[sid][d]==int(y[sid][d]) for d in DIMENSIONS) for sid in ids)/len(ids)
        result[m]={"sample_count":len(ids),"macro_f1":sum(z['f1'] for z in bydim.values())/8,
                   "macro_precision":sum(z['precision'] for z in bydim.values())/8,
                   "macro_recall":sum(z['recall'] for z in bydim.values())/8,
                   "mean_dim_accuracy":sum(z['accuracy'] for z in bydim.values())/8,
                   "eight_dim_exact_match":exact,"dimensions":bydim}
    return {"score_provenance":"SUPPLIED_GOLD_NOT_INDEPENDENTLY_CERTIFIED", "prediction_sha256":sha(predictions),"gold_sha256":sha(gold),"models":result}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--predictions',type=Path,required=True)
    p.add_argument('--gold',type=Path,required=True)
    p.add_argument('--expected-predictions-sha256')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    result=score(a.predictions,a.gold,a.expected_predictions_sha256)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for n,v in result['models'].items():print(n,'macro F1',round(v['macro_f1'],6),'exact',round(v['eight_dim_exact_match'],6))

if __name__=='__main__':main()
