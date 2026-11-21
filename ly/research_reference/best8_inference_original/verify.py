"""Independent recomputation of the five V14 OOF F1 values; V5 report audit.

Deliberately does NOT say that old V5 170-row metrics can be recomputed from
raw predictions: those predictions were not present in the source uploads.
"""
from __future__ import annotations
import json
from pathlib import Path
import pandas as pd
import numpy as np
from .constants import (
    LABELS, RESEARCH_LABELS, V5_LABELS, HISTORICAL_TARGETS,
    RESEARCH_FAMILY_TO_PRED_PREFIX,
)
from .data import load_development, digest_file


def f1_from_counts(y, pred):
    y=np.asarray(y,dtype=np.int8);pred=np.asarray(pred,dtype=np.int8)
    if y.shape!=pred.shape or not np.isin(y,[0,1]).all() or not np.isin(pred,[0,1]).all():
        raise ValueError('Shapes/values of labels and predictions invalid')
    tp=int(((y==1)&(pred==1)).sum())
    fp=int(((y==0)&(pred==1)).sum())
    fn=int(((y==1)&(pred==0)).sum())
    tn=int(((y==0)&(pred==0)).sum())
    f1=2*tp/(2*tp+fp+fn) if (2*tp+fp+fn) else 0.0
    return {'f1':float(f1),'tp':tp,'fp':fp,'fn':fn,'tn':tn,'support':int(y.sum())}


def verify_artifacts(artifact_dir):
    artifact_dir=Path(artifact_dir)
    manifest_path=artifact_dir.parent/'artifact_sha256_manifest.json'
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    for rel,expected in manifest.items():
        path=artifact_dir.parent/rel
        if not path.is_file() or digest_file(path)!=expected:
            raise ValueError(f'Original artifact changed or absent: {rel}')
    reg=json.loads((artifact_dir/'exp0102_champion_registry.json').read_text(encoding='utf-8'))
    if digest_file(artifact_dir/'research_head_bank_RESEARCH_ONLY.joblib')!=reg['research_head_bank_sha256']:
        raise ValueError('V14 Head Bank SHA not as recorded in registry')
    if digest_file(artifact_dir/'v5_model_bundle.joblib')!=reg['production_active']['model_bundle_sha256']:
        raise ValueError('V5 bundle SHA not as recorded in registry')
    return True


def verify_historical(artifact_dir, *, strict=True):
    artifact_dir=Path(artifact_dir)
    verify_artifacts(artifact_dir)
    data=load_development(artifact_dir)
    reg=data['registry']
    oof=pd.read_csv(artifact_dir/'exp0102_oof_predictions.csv.gz',compression='gzip')
    if len(oof)!=3037 or len(oof.sample_id.unique())!=3037:
        raise ValueError('Historical 3037 OOF rows/IDs not intact')
    if oof.sample_id.tolist()!=data['sample_ids']:
        raise ValueError('OOF rows not aligned with frozen manifest ordering')
    report={
        'schema_version':'LY_BEST8_EVIDENCE_v1',
        'status':'HISTORICAL_EVIDENCE_VERIFIED_ONLY_NOT_UNIFIED_BLIND_TEST',
        'sources': {
            'v14':'V14 research 3037 OOF; 5 selected families; post-hoc research selection bias possible',
            'v5':'V5 supplied corrected metrics on historical 170 rows; no raw test predictions to re-score',
        },
        'source_rows':{'v14_oof':3037,'v5_legacy_report':170},
        'per_label':{},
        'model_is_production_ready':False,
        'encoder_parity_verified':False,
        'unified_independent_blind_test_completed':False,
    }
    for label in RESEARCH_LABELS:
        j=LABELS.index(label)
        true=oof['true_'+label].to_numpy(dtype=int)
        if not np.array_equal(true,data['y'][:,j]):
            raise ValueError(f'OOF and audited Gold labels disagree: {label}')
        family=reg['research_champions'][label]['family']
        prefix=RESEARCH_FAMILY_TO_PRED_PREFIX[family]
        predictions=oof[f'{prefix}_pred_{label}'].to_numpy(dtype=int)
        stats=f1_from_counts(true,predictions)
        expected=float(HISTORICAL_TARGETS[label])
        registry=float(reg['research_champions'][label]['selected_family_oof_f1'])
        if strict and not (abs(stats['f1']-expected)<1e-12 and abs(stats['f1']-registry)<1e-12):
            raise AssertionError(f'V14 F1 mismatch for {label}: {stats["f1"]} vs {expected}')
        report['per_label'][label]={
            **stats,
            'historical_target':expected,
            'source':'V14_OOF_RECOMPUTED_FROM_GROUND_TRUTH_AND_PREDICTIONS',
            'family':family,
            'assessment':'REPRODUCED_AS_HISTORICAL_OOF',
        }
    v5=json.loads((artifact_dir/'v5_metrics_corrected_v1.json').read_text(encoding='utf-8'))
    if int(v5['test_rows']) != 170:
        raise ValueError('V5 report row count mismatch')
    for label in V5_LABELS:
        stats=v5['per_label'][label]
        f1=float(stats['f1']);prec=float(stats['precision']);recall=float(stats['recall'])
        harmonic=2*prec*recall/(prec+recall) if prec+recall else 0.
        if strict and (abs(f1-harmonic)>1e-12 or abs(f1-HISTORICAL_TARGETS[label])>1e-12):
            raise AssertionError(f'V5 corrected report does not match {label}')
        report['per_label'][label]={
            'f1':f1,'historical_target':HISTORICAL_TARGETS[label],
            'precision':prec,'recall':recall,'support':int(stats['positive_support']),
            'source':'V5_CORRECTED_REPORT_ONLY_NOT_RAW_PREDICTION_RECOMPUTATION',
            'assessment':'SOURCE_REPORT_AND_F1_ARITHMETIC_CONFIRMED_NOT_INDEPENDENTLY_RESCORED',
        }
    report['historical_peaks_arithmetic_mean_NOT_unified_macro_f1']=float(np.mean(list(HISTORICAL_TARGETS.values())))
    return report


def save_json(path, payload):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    return path
