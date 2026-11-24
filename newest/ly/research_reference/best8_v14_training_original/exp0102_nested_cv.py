#!/usr/bin/env python3
"""EXP-01/02 nested grouped OOF.

Each outer fold has a 3-fold INNER model/threshold search. The outer rows
are never used to fit features, class weights, fusion weights or thresholds.
V5 is reference-only because its per-sample training provenance is absent.

F0: 384d original V12 research embedding + LogisticRegression
F1: word(1,2)+char_wb(3,5)+2*embedding + LogisticRegression
F2: alpha*embedding_LR+(1-alpha)*lexical_LR (SAME prompt-only text)

Run once per fold to keep memory modest; `finalize_registry.py` aggregates.
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, f1_score

from ly_exp_common import (
    LABELS,SEED,C_GRID,CLASS_WEIGHTS,ALPHAS,FAMILIES,THRESHOLDS,
    fixed_group_folds,load_verified,threshold_for_inner,
    sha256_file,safe_json,sha_obj,
)

CONFIGS=[{"C":c,"class_weight":w} for c in C_GRID for w in CLASS_WEIGHTS]
EMB_SCALE=2.0

def make_features(train_texts, eval_texts, train_emb, eval_emb):
    word=TfidfVectorizer(analyzer="word",ngram_range=(1,2),
                         max_features=25000,min_df=2,
                         sublinear_tf=True,strip_accents="unicode")
    char=TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),
                         max_features=35000,min_df=2,sublinear_tf=True)
    wt=word.fit_transform(train_texts)
    we=word.transform(eval_texts)
    ct=char.fit_transform(train_texts)
    ce=char.transform(eval_texts)
    lex_tr=sparse.hstack([wt,ct],format="csr")
    lex_ev=sparse.hstack([we,ce],format="csr")
    emb_tr=sparse.csr_matrix(np.asarray(train_emb,dtype=np.float64))
    emb_ev=sparse.csr_matrix(np.asarray(eval_emb,dtype=np.float64))
    early_tr=sparse.hstack([lex_tr,EMB_SCALE*emb_tr],format="csr")
    early_ev=sparse.hstack([lex_ev,EMB_SCALE*emb_ev],format="csr")
    return {
        "emb":(emb_tr,emb_ev),
        "lex":(lex_tr,lex_ev),
        "early":(early_tr,early_ev),
    }

def fit_and_predict(xtr,xev,y,cfg):
    if len(np.unique(y))<2:
        return np.full(xev.shape[0],float(np.mean(y)),dtype="float32")
    lr=LogisticRegression(C=cfg["C"],class_weight=cfg["class_weight"],
                          solver="liblinear",random_state=SEED,max_iter=500)
    lr.fit(xtr,y)
    return lr.predict_proba(xev)[:,list(lr.classes_).index(1)].astype("float32")

def best_hyper(y,label,arrays,family):
    """Only INNER OOF labels and predictions reach this function."""
    candidates=[]
    for cid,cfg in enumerate(CONFIGS):
        if family=="F0_EMBED_LR":
            options=[(1.0,arrays["emb"][cid])]
        elif family=="F1_EARLY_LR":
            options=[(1.0,arrays["early"][cid])]
        elif family=="F2_LATE_FUSION":
            options=[(alpha,alpha*arrays["emb"][cid]+
                             (1-alpha)*arrays["lex"][cid]) for alpha in ALPHAS]
        else:
            raise ValueError(family)
        for alpha,p in options:
            t,thsrc=threshold_for_inner(label,y,p)
            pred=(p>=t)
            f1=float(f1_score(y,pred,zero_division=0))
            ap=float(average_precision_score(y,p)) if np.unique(y).size==2 else -1.0
            # Deterministic tie-break: F1 > AP > middle threshold > fewer params.
            key=(round(f1,9),round(ap,9),-abs(t-.5),-abs(alpha-.5),-cid)
            candidates.append((key,{"family":family,"cid":int(cid),
                         "config":cfg,"alpha":float(alpha),
                         "threshold":float(t),"threshold_source":thsrc,
                         "inner_oof_f1":f1,"inner_oof_ap":max(0.0,ap),
                         "inner_positive_support":int(np.sum(y)),
                         "inner_negative_support":int(len(y)-np.sum(y))}))
    return max(candidates,key=lambda item:item[0])[1]

def choose_family_from_inner(choices):
    """Research policy: nested choice uses inner data only, NOT outer labels."""
    # More complex families must beat simpler family when F1/AP are tied.
    order={"F0_EMBED_LR":2,"F1_EARLY_LR":1,"F2_LATE_FUSION":0}
    return max(FAMILIES,key=lambda f:(
        round(choices[f]["inner_oof_f1"],7),
        round(choices[f]["inner_oof_ap"],7),
        order[f]))

def fold_run(root,out,fold,verbose=True):
    d=load_verified(root)
    outer=fixed_group_folds(d.groups,5)
    if fold not in range(len(outer)):
        raise ValueError("fold must be 0 through 4")
    otr,ote=outer[fold]
    inner=fixed_group_folds(d.groups[otr],3)
    trainlabels=d.y[otr]
    n=len(otr)
    t0=time.monotonic()
    # each OOF matrix is indexed by the outer-training subset, NOT global rows
    oof={
        core:np.full((len(CONFIGS),n,len(LABELS)),np.nan,dtype="float32")
        for core in ("emb","early","lex")
    }
    for kk,(itr,ival) in enumerate(inner):
        itrain=otr[itr];ieval=otr[ival]
        features=make_features([d.texts[i] for i in itrain],
                               [d.texts[i] for i in ieval],
                               d.E[itrain],d.E[ieval])
        for core in ("emb","early","lex"):
            xtr,xval=features[core]
            for cid,cfg in enumerate(CONFIGS):
                for j,label in enumerate(LABELS):
                    oof[core][cid,ival,j]=fit_and_predict(
                        xtr,xval,d.y[itrain,j],cfg)
        if verbose:
            print(f"fold {fold} inner {kk+1}/3 complete; elapsed {time.monotonic()-t0:.1f}s",
                  flush=True)
        del features
    if any(not np.isfinite(v).all() for v in oof.values()):
        raise RuntimeError("A row did not receive exactly one inner OOF prediction")

    # All inner OOF outputs are fit without seeing corresponding inner validation labels
    # in any feature fitting or classifier fitting step.
    choices={family:{} for family in FAMILIES}
    selected={}
    for j,label in enumerate(LABELS):
        by_config={core:oof[core][:,:,j] for core in ("emb","early","lex")}
        for family in FAMILIES:
            choices[family][label]=best_hyper(trainlabels[:,j],label,by_config,family)
        selected[label]=choose_family_from_inner({f:choices[f][label] for f in FAMILIES})

    feat_outer=make_features([d.texts[i] for i in otr],
                             [d.texts[i] for i in ote],
                             d.E[otr],d.E[ote])
    # cache core estimators across models in same fold, per dimension/config
    fitted_cache={}
    def prob(core,cid,j):
        key=(core,cid,j)
        if key not in fitted_cache:
            fit,ev=feat_outer[core]
            fitted_cache[key]=fit_and_predict(fit,ev,d.y[otr,j],CONFIGS[cid])
        return fitted_cache[key]
    family_p={family:np.zeros((len(ote),len(LABELS)),dtype="float32")
              for family in FAMILIES}
    family_pred={family:np.zeros((len(ote),len(LABELS)),dtype="int8")
                 for family in FAMILIES}
    family_t={family:np.zeros((len(ote),len(LABELS)),dtype="float32")
              for family in FAMILIES}
    selected_p=np.zeros((len(ote),len(LABELS)),dtype="float32")
    selected_pred=np.zeros((len(ote),len(LABELS)),dtype="int8")
    selected_t=np.zeros((len(ote),len(LABELS)),dtype="float32")
    for j,label in enumerate(LABELS):
        for fam in FAMILIES:
            ch=choices[fam][label]
            cid=ch["cid"];a=ch["alpha"];t=ch["threshold"]
            if fam=="F0_EMBED_LR":
                p=prob("emb",cid,j)
            elif fam=="F1_EARLY_LR":
                p=prob("early",cid,j)
            else:
                p=a*prob("emb",cid,j)+(1-a)*prob("lex",cid,j)
            family_p[fam][:,j]=p
            family_pred[fam][:,j]=(p>=t).astype("int8")
            family_t[fam][:,j]=t
        fav=selected[label]
        selected_p[:,j]=family_p[fav][:,j]
        selected_pred[:,j]=family_pred[fav][:,j]
        selected_t[:,j]=family_t[fav][:,j]

    from ly_exp_common import score_all
    scores={fam:score_all(d.y[ote],family_p[fam],family_pred[fam])
            for fam in FAMILIES}
    scores["INNER_SELECTED"]=score_all(d.y[ote],selected_p,selected_pred)
    out=Path(out);(out/"folds").mkdir(parents=True,exist_ok=True)
    (out/"reports").mkdir(parents=True,exist_ok=True)
    npz={"eval_index_dev":ote,"y":d.y[ote],"groups":d.groups[ote],
         "p_selected":selected_p,"pred_selected":selected_pred,
         "t_selected":selected_t}
    for fam in FAMILIES:
        tag=fam.split("_")[0].lower()
        npz[f"p_{tag}"]=family_p[fam]
        npz[f"pred_{tag}"]=family_pred[fam]
        npz[f"t_{tag}"]=family_t[fam]
    np.savez_compressed(out/"folds"/f"fold_{fold:02d}.npz",**npz)
    result={
        "experiment_ids":["EXP-01","EXP-02"],
        "fold":fold,
        "source":"V12 RECONSTRUCTED_TOKENIZER_RESEARCH_ONLY",
        "selection_policy":"OUTER 5-fold group / INNER 3-fold group CV",
        "data_hashes":d.hashes,
        "config_digest":sha_obj({"C":C_GRID,"weights":CLASS_WEIGHTS,
                                 "alphas":ALPHAS,"threshold_grid":THRESHOLDS.tolist(),
                                 "lexical":"prompt_only_v13",
                                 "embedding_scale":EMB_SCALE}),
        "outer_train_rows":len(otr),"outer_test_rows":len(ote),
        "outer_train_groups":len(np.unique(d.groups[otr])),
        "outer_test_groups":len(np.unique(d.groups[ote])),
        "outer_test_positive_counts":dict(zip(LABELS,map(int,d.y[ote].sum(axis=0)))),
        "inner_fold_train_sizes":[len(x[0]) for x in inner],
        "outer_scores":scores,"choices":choices,
        "selected_family_by_label":selected,
        "v5_crossval_eligible":False,
        "seconds":round(time.monotonic()-t0,3)
    }
    safe_json(out/"folds"/f"fold_{fold:02d}.json",result)
    if verbose:
        print("fold",fold,"DONE",round(time.monotonic()-t0,1),"sec; macro",
              {k:round(v["macro_f1"],4) for k,v in scores.items()},flush=True)
    return result

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--fold",type=int,required=True)
    args=ap.parse_args()
    fold_run(args.root,args.out,args.fold)
