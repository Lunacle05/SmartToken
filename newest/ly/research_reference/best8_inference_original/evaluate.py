"""Evaluate newly labeled, separately frozen test sets without re-tuning thresholds."""
from __future__ import annotations
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd
from .constants import LABELS
from .verify import f1_from_counts


def evaluate_predictions(pred_csv, gold_csv, artifact_dir, *, allow_historical_overlap=False):
    pred=pd.read_csv(pred_csv,low_memory=False)
    gold=pd.read_csv(gold_csv,low_memory=False)
    if 'sample_id' not in pred or 'sample_id' not in gold:
        raise ValueError('pred/gold CSV both require sample_id')
    if pred.sample_id.duplicated().any() or gold.sample_id.duplicated().any():
        raise ValueError('Duplicate sample_id not allowed for evaluation')
    if not len(pred):
        raise ValueError('Empty predictions')
    if not allow_historical_overlap:
        manifest=pd.read_csv(Path(artifact_dir)/'research_split_manifest.csv',usecols=['sample_id','prompt_sha256'])
        seen=set(manifest.sample_id.astype(str))
        overlap=seen & set(pred.sample_id.astype(str))
        if overlap:
            raise ValueError(f'Found {len(overlap)} sample IDs in historical research dataset. Use new, frozen, independent labels; --allow-historical-overlap only for diagnostics')
        if 'prompt' in pred.columns:
            frozen_hashes=set(manifest['prompt_sha256'].astype(str))
            prompt_hashes={hashlib.sha256(x.encode('utf-8')).hexdigest() for x in pred['prompt'].fillna('').astype(str)}
            if frozen_hashes & prompt_hashes:
                raise ValueError('Test prompt text duplicates historical research text even though sample ID differs; not an independent blind evaluation')
    joined=pred.merge(gold,on='sample_id',how='left',validate='one_to_one',suffixes=('','_gold'))
    if len(joined)!=len(pred):
        raise ValueError('Prediction/gold merge mismatch')
    score={}
    all_y=[];all_pred=[]
    for label in LABELS:
        k=f'pred_{label}'
        tk=next((col for col in (f'true_{label}',f'reviewer_{label}') if col in joined.columns),None)
        if k not in joined or tk is None or joined[k].isna().any() or joined[tk].isna().any():
            raise ValueError(f'Missing predictions/ground truth for {label}')
        y=joined[tk].to_numpy(dtype=int)
        p=joined[k].to_numpy(dtype=int)
        score[label]=f1_from_counts(y,p)
        all_y.append(y)
        all_pred.append(p)
    Y=np.stack(all_y,axis=1);P=np.stack(all_pred,axis=1)
    allflat=f1_from_counts(Y.ravel(),P.ravel())
    return {
        'status':'NEW_EVALUATION_RESULTS' if not allow_historical_overlap else 'DIAGNOSTIC_OVERLAPPING_DATA_NOT_BLIND',
        'rows':int(len(joined)),
        'per_label':score,
        'macro_f1':float(np.mean([score[l]['f1'] for l in LABELS])),
        'micro_f1':allflat['f1'],
        'exact_match':float(np.mean(np.all(Y==P,axis=1))),
        'model_head_selection_policy':'FROZEN_FROM_V14_V5_NO_HOLDOUT_SELECTION',
        'training_and_encoder_provenance_need_independent_review':True,
    }
