"""Shared verified data and statistics for LY EXP-00/01/02 research.

Frozen encoder may have seen overlapping training data before this study.
Only classifier/TF-IDF fit and thresholds have out-of-fold isolation.
Never tune to, or select a champion using, V12 historical research test rows.
Do not silently treat V5 pretrained heads as out-of-fold.
"""
from __future__ import annotations
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, f1_score
from sklearn.model_selection import GroupKFold

LABELS = ("coding", "math", "reasoning", "knowledge", "multimodal",
          "multilingual", "agents", "instruction_following")
SEED = 20261110
THRESHOLDS = np.round(np.arange(0.20,0.801,0.05),2)
C_GRID = (0.3, 1.0, 3.0)
CLASS_WEIGHTS = (None,"balanced")
ALPHAS = (0.0,0.25,0.50,0.75,1.0)
CORES = ("emb","early","lex")
FAMILIES = ("F0_EMBED_LR","F1_EARLY_LR","F2_LATE_FUSION")
MIN_SUPPORT_TO_TUNE_THRESHOLD = 15
LOW_SUPPORT_FIXED = {"multimodal"}

def sha256_file(path: Path) -> str:
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):
            h.update(b)
    return h.hexdigest()

def safe_json(path, data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n",
                    encoding="utf-8")

def sha_obj(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

@dataclass
class Dataset:
    root: Path
    frame: object
    E: np.ndarray
    y: np.ndarray
    groups: np.ndarray
    ids: list
    texts: list
    all_ids: np.ndarray
    dev_indices: np.ndarray
    historic_test_indices: np.ndarray
    hashes: dict
    info: dict

def load_verified(root: Path) -> Dataset:
    root=Path(root).resolve()
    sys.path.insert(0,str(root/"src"))
    from ly_v11_strict_pipeline import verify_inputs,text_digest
    frame,groups,splits,info=verify_inputs(root)
    em=root/"output"/"embeddings_original_weights_reconstructed_json.npy"
    mani=root/"output"/"embedding_source_manifest.json"
    metadata=json.loads(mani.read_text(encoding="utf-8"))
    X=np.load(em,allow_pickle=False,mmap_mode="r")
    if X.shape!=(3831,384) or not np.isfinite(X).all():
        raise ValueError("Embedding shape/content was changed")
    if metadata.get("mode")!="prompt_only" or metadata.get("max_length")!=128:
        raise ValueError("Embeddings not from frozen V12 current user prompt / 128")
    if metadata.get("text_digest")!=text_digest(frame,"prompt_only"):
        raise ValueError("Cached embedding does not match sample_id/prompt ordering")
    if metadata.get("embedding_sha256")!=hashlib.sha256(X.tobytes()).hexdigest():
        raise ValueError("Cached embedding bytes no longer match V12 audited digest")
    # do not train, calibrate, transform-fit, or tune on the historical test
    devidx=np.sort(np.r_[splits["train"],splits["valid"]])
    testidx=np.asarray(splits["test"],dtype=int)
    if len(devidx)!=3037 or len(testidx)!=794:
        raise ValueError("Unexpected split sizes")
    if set(devidx)&set(testidx):
        raise ValueError("Research holdout leaked into dev")
    ids=frame.iloc[devidx].sample_id.astype(str).tolist()
    if len(ids)!=len(set(ids)):
        raise ValueError("Duplicate sample ids within dev")
    texts=frame.iloc[devidx].prompt.fillna("").astype(str).tolist()
    labels=frame.iloc[devidx][list(LABELS)].to_numpy(dtype=int)
    if not np.isin(labels,[0,1]).all():
        raise ValueError("Labels must be 0 or 1")
    grp=groups[devidx]
    if set(grp)&set(groups[testidx]):
        raise ValueError("Historical test shares a group with development pool")
    return Dataset(root,frame,np.asarray(X[devidx],dtype="float32"),
                   labels,np.asarray(grp),ids,texts,
                   frame.sample_id.astype(str).to_numpy(),devidx,testidx,
                   hashes={"embedding":sha256_file(em),"embedding_manifest":sha256_file(mani),
                           "split_manifest":sha256_file(root/"inputs/research_split_manifest.csv"),
                           "labels_development":hashlib.sha256(labels.tobytes()).hexdigest(),
                           "dev_ids":sha_obj(ids)},
                   info=info)

def fixed_group_folds(groups, n_splits=5):
    groups=np.asarray(groups)
    folds=list(GroupKFold(n_splits=n_splits).split(np.zeros(len(groups)),groups=groups))
    count=np.zeros(len(groups),dtype=int)
    for i,(tr,te) in enumerate(folds):
        if len(set(groups[tr])&set(groups[te])):
            raise RuntimeError(f"Group leakage within fold {i}")
        count[te]+=1
    if not np.all(count==1):
        raise RuntimeError("Each row must occur in exactly one evaluation fold")
    return folds

def metrics_per_label(y, pred, p):
    y=np.asarray(y,dtype=int)
    pred=np.asarray(pred,dtype=int)
    tp=int(((y==1)&(pred==1)).sum())
    fp=int(((y==0)&(pred==1)).sum())
    fn=int(((y==1)&(pred==0)).sum())
    tn=int(((y==0)&(pred==0)).sum())
    f1=float(2*tp/(2*tp+fp+fn)) if 2*tp+fp+fn else 0.0
    prec=float(tp/(tp+fp)) if tp+fp else 0.0
    rec=float(tp/(tp+fn)) if tp+fn else 0.0
    ap=float(average_precision_score(y,p)) if np.unique(y).size==2 else None
    return {"f1":f1,"precision":prec,"recall":rec,
            "average_precision":ap,"tp":tp,"fp":fp,"fn":fn,"tn":tn,
            "positive_support":int(y.sum()),"negative_support":int((1-y).sum())}

def score_all(y,p,pred):
    bylabel={label:metrics_per_label(y[:,j],pred[:,j],p[:,j])
             for j,label in enumerate(LABELS)}
    return {"macro_f1":float(np.mean([s["f1"] for s in bylabel.values()])),
            "micro_f1":float(f1_score(y.reshape(-1),pred.reshape(-1),zero_division=0)),
            "exact_match":float(np.mean(np.all(y==pred,axis=1))),
            "bitwise_accuracy":float(np.mean(y==pred)),
            "per_label":bylabel}

def threshold_for_inner(label, y, probs):
    if (label in LOW_SUPPORT_FIXED or min(int(np.sum(y)),len(y)-int(np.sum(y)))
        < MIN_SUPPORT_TO_TUNE_THRESHOLD):
        return .5,"FIXED_LOW_SUPPORT"
    # Maximize F1. On ties prefer a threshold closest to the neutral 0.5.
    best=max(((float(f1_score(y,probs>=t,zero_division=0)),
               -abs(float(t)-0.5), float(t)) for t in THRESHOLDS))
    return float(best[-1]), "INNER_OOF_F1"

def paired_group_bootstrap(y, pa, pb, groups, repeats=1500, seed=SEED):
    """Difference F1(pb)-F1(pa) on the same grouped rows, descriptive CI."""
    y=np.asarray(y,dtype=int);pa=np.asarray(pa,dtype=int);pb=np.asarray(pb,dtype=int)
    _, inv=np.unique(groups,return_inverse=True)
    n=int(inv.max())+1
    def parts(pred):
        return np.vstack([np.bincount(inv,weights=(y&pred),minlength=n),
                          np.bincount(inv,weights=((1-y)&pred),minlength=n),
                          np.bincount(inv,weights=(y&(1-pred)),minlength=n)]).astype(np.float64)
    aa=parts(pa);bb=parts(pb)
    rng=np.random.default_rng(seed)
    sampled=rng.integers(0,n,size=(repeats,n))
    def f1(cm):
        tp=cm[0][sampled].sum(axis=1)
        fp=cm[1][sampled].sum(axis=1)
        fn=cm[2][sampled].sum(axis=1)
        return np.divide(2*tp,2*tp+fp+fn,out=np.zeros_like(tp),where=(2*tp+fp+fn)>0)
    dif=f1(bb)-f1(aa)
    return {"diff_f1":float(metrics_per_label(y,pb,pb.astype(float))["f1"]-metrics_per_label(y,pa,pa.astype(float))["f1"]),
            "description":"paired group bootstrap 95% descriptive CI; no blind test",
            "ci95":[float(np.quantile(dif,0.025)),float(np.quantile(dif,0.975))],
            "bootstrap_repeats":repeats,"groups":n,"seed":seed}
