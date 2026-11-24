"""Executable 5x V14 research + 3x V5 heads, separately sourced embeddings.

Head Bank does not include an encoder. A V5 SentenceTransformer tokenizer/encoder
is distributed separately. V14 V12 encoder parity remains unverified; do not
claim independent held-out performance merely by calling this predictor.
"""
from __future__ import annotations
import json
from pathlib import Path

import joblib
import numpy as np
from scipy import sparse
from .constants import LABELS, RESEARCH_LABELS, V5_LABELS, EXPECTED_RESEARCH_FAMILY
from .data import digest_file


def validate_embeddings(x, expected_rows: int, name: str) -> np.ndarray:
    x=np.asarray(x,dtype=np.float32)
    if x.ndim!=2 or x.shape!=(expected_rows,384) or not np.isfinite(x).all():
        raise ValueError(f'{name} must have shape ({expected_rows},384) and be finite')
    return x


class UnifiedBest8:
    """Loads 8 original heads and applies their own frozen thresholds.

    This preserves head selection; it does NOT jointly retrain a model or
    reproduce 8 historical F1 values on a single held-out dataset.
    """
    def __init__(self, artifact_dir):
        artifact_dir=Path(artifact_dir)
        reg=json.loads((artifact_dir/'exp0102_champion_registry.json').read_text(encoding='utf-8'))
        research_path=artifact_dir/'research_head_bank_RESEARCH_ONLY.joblib'
        v5_path=artifact_dir/'v5_model_bundle.joblib'
        if digest_file(research_path)!=reg['research_head_bank_sha256']:
            raise ValueError('V14 Head Bank weight SHA256 mismatch')
        if digest_file(v5_path)!=reg['production_active']['model_bundle_sha256']:
            raise ValueError('V5 model weight SHA256 mismatch')
        # Joblib/Pickle may execute code. Load ONLY bundled files from trusted sources.
        self.research=joblib.load(research_path)
        self.v5=joblib.load(v5_path)
        self.registry=reg
        self.artifact_dir=artifact_dir
        if set(self.research.get('labels',[]))!=set(LABELS):
            raise ValueError('V14 labels not as expected')
        if set(self.v5.get('label_cols',[]))!=set(LABELS):
            raise ValueError('V5 labels not as expected')
        if self.research.get('embedding_scale')!=2.0:
            raise ValueError('Unexpected research embedding scale')
        for label in RESEARCH_LABELS:
            r=self.research['heads'][label]
            rr=reg['research_champions'][label]
            if r['family']!=rr['family'] or r['family']!=EXPECTED_RESEARCH_FAMILY[label]:
                raise ValueError(f'Champion family mismatch for {label}')
            if abs(float(r['threshold'])-float(rr['final_fit_threshold']))>1e-9:
                raise ValueError(f'V14 threshold mismatch for {label}')
        legacy=json.loads((artifact_dir/'v5_metrics_corrected_v1.json').read_text(encoding='utf-8'))
        for label in V5_LABELS:
            if abs(float(self.v5['thresholds'][label])-float(legacy['per_label'][label]['threshold']))>1e-9:
                raise ValueError(f'V5 threshold mismatch for {label}')
        self.legacy_metrics=legacy

    def predict(self, prompts, research_embeddings, v5_embeddings=None, *,
                accept_unverified_shared_embedding=False):
        """predict with V12-style E for V14 and original V5 E for 3 V5 heads.

        Passing the same embedding to both requires an explicit, research-only
        opt-in; the two tokenization/preprocessing pipelines are not proved equal.
        """
        prompts=[str(x) for x in prompts]
        n=len(prompts)
        if n==0: raise ValueError('Empty input is not a valid evaluation')
        E=validate_embeddings(research_embeddings,n,'V14 research embedding')
        if v5_embeddings is None:
            if not accept_unverified_shared_embedding:
                raise ValueError('Provide separate V5 embeddings, or explicitly accept encoder parity risk')
            EV5=E
        else:
            EV5=validate_embeddings(v5_embeddings,n,'V5 embedding')
        w=self.research['word_vectorizer'].transform(prompts)
        c=self.research['char_vectorizer'].transform(prompts)
        lex=sparse.hstack([w,c],format='csr')
        emb=sparse.csr_matrix(np.asarray(E,dtype=np.float64))
        early=sparse.hstack([lex,2.0*emb],format='csr')
        p=np.zeros((n,len(LABELS)),dtype=np.float64)
        pred=np.zeros((n,len(LABELS)),dtype=np.int8)
        for j,label in enumerate(LABELS):
            if label in RESEARCH_LABELS:
                head=self.research['heads'][label]
                if head['family']=='F0_EMBED_LR':
                    value=head['estimators']['emb'].predict_proba(emb)[:,1]
                elif head['family']=='F1_EARLY_LR':
                    value=head['estimators']['early'].predict_proba(early)[:,1]
                elif head['family']=='F2_LATE_FUSION':
                    alpha=float(head['alpha'])
                    value=alpha*head['estimators']['emb'].predict_proba(emb)[:,1] + (1-alpha)*head['estimators']['lex'].predict_proba(lex)[:,1]
                else:
                    raise ValueError(f'Unknown V14 model family: {head["family"]}')
                threshold=float(head['threshold'])
            elif label in V5_LABELS:
                value=self.v5['estimators'][label].predict_proba(np.asarray(EV5,dtype=np.float64))[:,1]
                threshold=float(self.v5['thresholds'][label])
            else: raise RuntimeError(f'Unknown label: {label}')
            p[:,j]=value
            pred[:,j]=(value>=threshold).astype(np.int8)
        if not np.isfinite(p).all() or (p<0).any() or (p>1).any():
            raise RuntimeError('Model returned invalid probabilities')
        return p,pred

    def threshold_for(self,label):
        return float(self.research['heads'][label]['threshold'] if label in RESEARCH_LABELS
                     else self.v5['thresholds'][label])

    def source_for(self,label):
        return 'V14_HISTORICAL_RESEARCH_ONLY' if label in RESEARCH_LABELS else 'V5_LEGACY_170_TEST'
