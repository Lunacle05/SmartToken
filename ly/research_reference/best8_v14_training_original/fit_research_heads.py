#!/usr/bin/env python3
"""Fit RESEARCH-ONLY challenger heads from 3037 development rows after OOF gates.

This is not a production promotion. Never fit on 794 historical research rows,
nor silently score new strings with unrelated cached embeddings.
"""
from __future__ import annotations
import argparse
import json
import time
from pathlib import Path

import joblib
import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

from ly_exp_common import LABELS,SEED,fixed_group_folds,load_verified,sha256_file,safe_json
from exp0102_nested_cv import CONFIGS,EMB_SCALE,best_hyper,fit_and_predict,make_features

def predict_from_embedding(bundle,prompts,E):
    """Use only embeddings from SAME encoder/text setup; no encoder is bundled."""
    if len(prompts)!=len(E):
        raise ValueError("Prompt/embedding row mismatch")
    E=np.asarray(E,dtype="float32")
    if E.ndim!=2 or E.shape[1]!=384 or not np.isfinite(E).all():
        raise ValueError("Expected aligned, finite 384-dimensional embeddings")
    w=bundle["word_vectorizer"].transform(prompts)
    c=bundle["char_vectorizer"].transform(prompts)
    lex=sparse.hstack([w,c],format="csr")
    emb=sparse.csr_matrix(np.asarray(E,dtype=np.float64))
    early=sparse.hstack([lex,EMB_SCALE*emb],format="csr")
    p=np.zeros((len(prompts),8),dtype="float64")
    pred=np.zeros_like(p,dtype="int8")
    for j,label in enumerate(LABELS):
        head=bundle["heads"][label]
        if head["family"]=="F0_EMBED_LR":
            pj=head["estimators"]["emb"].predict_proba(emb)[:,1]
        elif head["family"]=="F1_EARLY_LR":
            pj=head["estimators"]["early"].predict_proba(early)[:,1]
        elif head["family"]=="F2_LATE_FUSION":
            a=head["alpha"]
            pj=a*head["estimators"]["emb"].predict_proba(emb)[:,1]+(1-a)*head["estimators"]["lex"].predict_proba(lex)[:,1]
        else:
            raise ValueError("Unrecognized head family")
        p[:,j]=pj
        pred[:,j]=(pj>=head["threshold"]).astype("int8")
    return p,pred

def run(root,out):
    start=time.monotonic()
    d=load_verified(root)
    report=Path(out)/"reports"/"exp0102_champion_registry.json"
    registry=json.loads(report.read_text(encoding="utf-8"))
    if registry["data_provenance"]!=d.hashes:
        raise ValueError("Cannot fit heads on altered data")
    n=len(d.ids)
    inner=fixed_group_folds(d.groups,3)
    # The full-dev inner CV selects hyperparameters + thresholds WITHOUT
    # touching any of the 794 historical research holdout labels.
    cache={core:np.full((len(CONFIGS),n,8),np.nan,dtype="float32")
           for core in ("emb","early","lex")}
    for k,(tr,te) in enumerate(inner):
        features=make_features([d.texts[i] for i in tr],
                               [d.texts[i] for i in te],
                               d.E[tr],d.E[te])
        for core in ("emb","early","lex"):
            xtr,xte=features[core]
            for ic,cfg in enumerate(CONFIGS):
                for j in range(8):
                    cache[core][ic,te,j]=fit_and_predict(xtr,xte,d.y[tr,j],cfg)
        print(f"full-dev inner fold {k+1}/3 complete; {time.monotonic()-start:.1f}s",flush=True)
        del features
    if any(not np.isfinite(v).all() for v in cache.values()):
        raise RuntimeError("Full development pool did not receive 3-fold OOF")

    # Final fitting (vectorizers fit on development data only).
    w=TfidfVectorizer(analyzer="word",ngram_range=(1,2),max_features=25000,
                      min_df=2,sublinear_tf=True,strip_accents="unicode")
    c=TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),max_features=35000,
                      min_df=2,sublinear_tf=True)
    ww=w.fit_transform(d.texts)
    cc=c.fit_transform(d.texts)
    lex=sparse.hstack([ww,cc],format="csr")
    emb=sparse.csr_matrix(np.asarray(d.E,dtype=np.float64))
    early=sparse.hstack([lex,EMB_SCALE*emb],format="csr")

    heads={}
    final_configs={}
    for j,label in enumerate(LABELS):
        family=registry["research_champions"][label]["family"]
        values={core:cache[core][:,:,j] for core in cache}
        ch=best_hyper(d.y[:,j],label,values,family)
        cid=ch["cid"];cfg=CONFIGS[cid]
        def train_lr(x):
            model=LogisticRegression(C=cfg["C"],class_weight=cfg["class_weight"],
                                    solver="liblinear",max_iter=500,
                                    random_state=SEED)
            model.fit(x,d.y[:,j])
            return model
        estimators={}
        if family=="F0_EMBED_LR":
            estimators["emb"]=train_lr(emb)
        elif family=="F1_EARLY_LR":
            estimators["early"]=train_lr(early)
        elif family=="F2_LATE_FUSION":
            estimators["emb"]=train_lr(emb)
            estimators["lex"]=train_lr(lex)
        else:
            raise ValueError(f"Unknown family {family}")
        heads[label]={
            "family":family,"estimators":estimators,
            "alpha":ch["alpha"],"threshold":ch["threshold"],"inner_choice":ch}
        final_configs[label]=ch
        print(f"fitted {label}: {family}, threshold={ch['threshold']:.2f}",flush=True)
    bundle={
        "version":"LY_V14_EXP0102_RESEARCH_ONLY",
        "labels":list(LABELS),
        "source_dataset":"V12_REVIEWED_3831_ONLY_TRAIN_AND_VALID_3037",
        "production_ready":False,
        "fast_tokenizer_parity_verified":False,
        "encoder":registry["shared_encoder"],
        "text_mode":"CURRENT_USER_PROMPT_ONLY",
        "max_length":128,
        "embedding_scale":EMB_SCALE,
        "data_hashes":d.hashes,
        "frozen_encoder_training_exposure_unknown":True,
        "oof_scoped_to":"CLASSIFIER_HEADS_AND_FITTED_LEXICAL_FEATURES_ONLY",
        "word_vectorizer":w,
        "char_vectorizer":c,
        "heads":heads,
        "training_rows":n,
        "historical_test_used_for_fit":False
    }
    model_path=Path(out)/"models"/"research_head_bank_RESEARCH_ONLY.joblib"
    model_path.parent.mkdir(parents=True,exist_ok=True)
    joblib.dump(bundle,model_path,compress=3)
    # Smoke test: function contract, shape and threshold.
    loaded=joblib.load(model_path)
    p,pred=predict_from_embedding(loaded,d.texts[:8],d.E[:8])
    assert p.shape==(8,8) and pred.shape==(8,8) and np.isfinite(p).all()
    for label in LABELS:
        item=registry["research_champions"][label]
        item["training_artifact"]="models/"+model_path.name
        item["final_fit_threshold"]=float(final_configs[label]["threshold"])
        item["final_fit_config"]=final_configs[label]["config"]
        item["final_fit_alpha"]=float(final_configs[label]["alpha"])
        item["trained_on_dev_rows"]=3037
        item["historical_research_test_used_for_fit"]=False
    registry["research_head_bank_sha256"]=sha256_file(model_path)
    registry["final_fit_duration_sec"]=round(time.monotonic()-start,2)
    safe_json(report,registry)
    safe_json(Path(out)/"reports"/"exp0102_final_fit_choices.json",{
        "status":"RESEARCH_ONLY_NOT_PRODUCTION_READY",
        "development_samples":3037,
        "final_choices":final_configs,
        "artifact_sha256":sha256_file(model_path),
        "holdout_evaluation_used":False,
        "smoke_test": "PASSED_8_SAMPLES",
        "seconds":round(time.monotonic()-start,2)
    })
    print(f"FINISHED {len(heads)} research heads in {time.monotonic()-start:.1f}s")
    return model_path

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    args=ap.parse_args()
    run(args.root,args.out)
