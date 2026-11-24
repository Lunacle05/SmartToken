"""Compare frozen LY classifiers on the SAME supplied inputs and optional gold.

No fitting, reweighting, threshold selection, or model promotion is performed.
Do not point this at historical repeated development VALID to select a winner.
The Gold CSV must be isolated and supplied separately from model-building.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ly.src.task_decomposer.research_backends import LABEL_COLS, build_classifier


def _read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _f1_counts(gold, pred):
    tp = sum(1 for y,p in zip(gold,pred) if y==1 and p==1)
    fp = sum(1 for y,p in zip(gold,pred) if y==0 and p==1)
    fn = sum(1 for y,p in zip(gold,pred) if y==1 and p==0)
    tn = sum(1 for y,p in zip(gold,pred) if y==0 and p==0)
    pp=tp+fp; ap=tp+fn
    return {"tp":tp,"fp":fp,"fn":fn,"tn":tn,
            "positive_support":ap,"negative_support":tn+fp,
            "precision":tp/pp if pp else 0.0,
            "recall":tp/ap if ap else 0.0,
            "f1":2*tp/(2*tp+fp+fn) if (2*tp+fp+fn) else 0.0,
            "no_positive_gold":ap==0}


def evaluate_predictions(rows, gold_map):
    if not rows:
        raise ValueError("empty predictions")
    ids = [r["sample_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate sample_ids in a model prediction file")
    if set(ids) != set(gold_map):
        raise ValueError("prediction IDs and Gold IDs must match exactly")
    per_label = {}
    by_source = defaultdict(dict)
    for label in LABEL_COLS:
        truths=[gold_map[r["sample_id"]][label] for r in rows]
        preds=[int(r[f"pred_{label}"]) for r in rows]
        per_label[label]=_f1_counts(truths,preds)
        sources=sorted({r.get("source") or "UNKNOWN" for r in rows})
        for source in sources:
            subset=[r for r in rows if (r.get("source") or "UNKNOWN")==source]
            by_source[source][label]=_f1_counts([gold_map[r["sample_id"]][label] for r in subset],
                                               [int(r[f"pred_{label}"]) for r in subset])
    return {"eight_dimension_positive_macro_f1":sum(per_label[d]["f1"] for d in LABEL_COLS)/len(LABEL_COLS),
            "per_dimension":per_label,"by_source":dict(by_source),"sample_count":len(rows)}


def run(inputs, gold, backends, outdir, allow_unverified_encoder=False, gold_provenance="UNVERIFIED"):
    rows=_read_csv(inputs)
    if not rows:raise ValueError("empty input file")
    keys=set(rows[0])
    for k in ("sample_id","text"):
        if k not in keys:raise ValueError(f"missing {k} column")
    ids=[r["sample_id"] for r in rows]
    if any(not x or not x.strip() for x in ids) or len(set(ids))!=len(ids):
        raise ValueError("sample_id must be nonblank and unique")
    if any(not r["text"] or not r["text"].strip() for r in rows):
        raise ValueError("all text values must be nonblank")
    gold_map=None
    if gold:
        labels=_read_csv(gold)
        if not labels:raise ValueError("empty Gold CSV")
        if any(k not in labels[0] for k in ["sample_id",*LABEL_COLS]):
            raise ValueError("Gold CSV must have sample_id and eight dimensions")
        if len({r['sample_id'] for r in labels}) != len(labels):
            raise ValueError("duplicate Gold sample_id")
        gold_map={}
        for r in labels:
            v={}
            for label in LABEL_COLS:
                if r[label] not in ('0','1'):raise ValueError(f"non-deterministic or invalid Gold label {r['sample_id']} {label}: {r[label]!r}")
                v[label]=int(r[label])
            gold_map[r['sample_id']]=v
        if set(gold_map)!=set(ids):raise ValueError('Gold IDs must match all input IDs exactly')
    outdir.mkdir(parents=True,exist_ok=True)
    result={"evaluation_status":"RESEARCH_ONLY_NO_PROMOTION", "model_training_or_fitting_performed":False,
            "threshold_search_performed":False,"gold_provenance":gold_provenance,
            "warning":"Evaluation provenance and train/test independence cannot be validated from these files alone; do not call this an independent blind test without external proof.",
            "models":{}}
    for name in backends:
        model=build_classifier(name,accept_unverified_encoder=allow_unverified_encoder)
        out=[]
        for source in rows:
            text=source["text"]; context=source.get("context") or ""
            if hasattr(model,'predict_all_dimensions'):
                scores=model.predict_all_dimensions(text,context)
                preds={label:int(float(scores[label])>=float(model.thresholds[label])) for label in LABEL_COLS}
            else:
                prediction=model.classify(text,context)
                labels=set(prediction['dimensions'])
                preds={label:int(label in labels) for label in LABEL_COLS}
                scores={label:prediction.get('dimension_confidence',{}).get(label) for label in LABEL_COLS}
            item={k:source.get(k,"") for k in ('sample_id','group_id','source')}
            item['model_id']=name
            for label in LABEL_COLS:
                item[f'pred_{label}']=preds[label]
                item[f'score_{label}']=scores[label] if scores[label] is not None else ''
                item[f'threshold_{label}']=float(model.thresholds[label])
            out.append(item)
        predpath=outdir/f'{name}_predictions.csv'
        with predpath.open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f, fieldnames=list(out[0]));w.writeheader();w.writerows(out)
        result['models'][name]={"prediction_file":predpath.name,"sample_count":len(out),
                                "metrics":evaluate_predictions(out,gold_map) if gold_map else None}
    result['comparison_validity']='SAME_INPUTS_SAME_GOLD_MODEL_FROZEN_BUT_GOLD_INDEPENDENCE_UNVERIFIED'
    (outdir/'evaluation_manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs',type=Path,required=True,help='CSV with sample_id, text, optional context,source,group_id; no labels required')
    p.add_argument('--gold',type=Path,help='Separate matching Gold CSV; otherwise prediction-only')
    p.add_argument('--outdir',type=Path,required=True)
    p.add_argument('--models',nargs='+',choices=['v5','candidate_c','best8','hybrid_h1'],default=['candidate_c','best8','hybrid_h1'])
    p.add_argument('--research-allow-unverified-encoder',action='store_true',help='Only for development; never production')
    p.add_argument('--gold-provenance',default='UNVERIFIED')
    a=p.parse_args()
    print(json.dumps(run(a.inputs,a.gold,a.models,a.outdir,a.research_allow_unverified_encoder,a.gold_provenance),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
