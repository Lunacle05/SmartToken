#!/usr/bin/env python3
"""Merge completed EXP-01/02 outer folds, evaluate honestly, and generate head registry.

NEVER choose a champion using historical 794-row research results.
V5 is a provenance-blocked PRODUCTION REFERENCE, not eligible for OOF rank.
"""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ly_exp_common import (LABELS,FAMILIES,SEED,sha_obj,safe_json,load_verified,
    fixed_group_folds,score_all,metrics_per_label,paired_group_bootstrap)

CANDIDATE_FAMILIES=(*FAMILIES,"INNER_SELECTED")

def load_folds(d,folder):
    folder=Path(folder)
    folds=fixed_group_folds(d.groups,5)
    n=len(d.ids)
    result={}
    expected=tuple(d.hashes.items())
    every=np.zeros(n,dtype=int)
    choice_rows=[]
    score_per_fold={}
    outer_fold_id=np.full(n,-1,dtype=int)
    arrays={family:{"p":np.full((n,8),np.nan,dtype="float32"),
                    "pred":np.full((n,8),-1,dtype="int8"),
                    "t":np.full((n,8),np.nan,dtype="float32")}
            for family in CANDIDATE_FAMILIES}
    for idx,(_,te) in enumerate(folds):
        meta_path=folder/f"fold_{idx:02d}.json"
        npz_path=folder/f"fold_{idx:02d}.npz"
        if not (meta_path.exists() and npz_path.exists()):
            raise FileNotFoundError(f"Missing complete fold {idx}: {meta_path}")
        meta=json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("data_hashes")!=d.hashes or meta.get("fold")!=idx:
            raise ValueError(f"Fold {idx}: provenance mismatch")
        if idx==0: expected_config_digest=meta["config_digest"]
        elif meta["config_digest"]!=expected_config_digest:
            raise ValueError("Fold configuration drift")
        saved=np.load(npz_path,allow_pickle=False)
        te_saved=saved["eval_index_dev"]
        if not np.array_equal(te_saved,te):
            raise ValueError(f"Fold {idx}: held-out sample IDs or ordering drift")
        if not np.array_equal(saved["y"],d.y[te]):
            raise ValueError(f"Fold {idx}: label mismatch")
        if not np.array_equal(saved["groups"],d.groups[te]):
            raise ValueError(f"Fold {idx}: group mismatch")
        for family in CANDIDATE_FAMILIES:
            tag="selected" if family=="INNER_SELECTED" else family.split("_")[0].lower()
            for key in ("p","pred","t"):
                value=saved[f"{key}_{tag}"]
                if value.shape!=(len(te),8):
                    raise ValueError(f"{family}/{key}: wrong shape")
                arrays[family][key][te]=value
        for lab in LABELS:
            for fam in FAMILIES:
                ch=meta["choices"][fam][lab]
                choice_rows.append({"fold":idx,"label":lab,**ch,
                          "selected_by_inner":meta["selected_family_by_label"][lab]==fam})
        score_per_fold[str(idx)]=meta["outer_scores"]
        outer_fold_id[te]=idx
        every[te]+=1
    if not np.all(every==1):
        raise ValueError("Outer test rows were not scored exactly once")
    for fam in CANDIDATE_FAMILIES:
        if not np.isfinite(arrays[fam]["p"]).all():
            raise ValueError(f"Nonfinite OOF predictions for {fam}")
        if not np.isfinite(arrays[fam]["t"]).all():
            raise ValueError(f"Nonfinite thresholds for {fam}")
        if not np.isin(arrays[fam]["pred"],[0,1]).all():
            raise ValueError(f"Invalid predictions for {fam}")
    return arrays,outer_fold_id,choice_rows,score_per_fold,expected_config_digest

def gate_for_label(y,p0,pred0,p1,pred1,g,fold_ids,label,seed):
    prior=metrics_per_label(y,pred0,p0)
    next_=metrics_per_label(y,pred1,p1)
    delta=next_["f1"]-prior["f1"]
    ap_drop=(prior["average_precision"] or 0)-(next_["average_precision"] or 0)
    prec_drop=prior["precision"]-next_["precision"]
    rec_drop=prior["recall"]-next_["recall"]
    fold_diffs={}
    good=0
    for k in range(5):
        sel=fold_ids==k
        old=metrics_per_label(y[sel],pred0[sel],p0[sel])["f1"]
        new=metrics_per_label(y[sel],pred1[sel],p1[sel])["f1"]
        diff=new-old
        fold_diffs[str(k)]=float(diff)
        good+=diff>=-0.02
    boot=paired_group_bootstrap(y,pred0,pred1,g,1500,seed)
    # Not a new-blind-test significance test; descriptive grouped uncertainty.
    checks={
        "pooled_oof_f1_improvement_at_least_0_02":delta>=0.02-1e-12,
        "at_least_4_of_5_folds_without_more_than_0_02_f1_degradation":good>=4,
        "pr_auc_drop_at_most_0_02":ap_drop<=0.02+1e-12,
        "precision_drop_at_most_0_03":prec_drop<=0.03+1e-12,
        "recall_drop_at_most_0_03":rec_drop<=0.03+1e-12,
        "group_bootstrap_95pct_lower_bound_above_zero":boot["ci95"][0]>0,
        "not_low_support_multimodal":label!="multimodal",
    }
    return {"eligible_for_research_head_upgrade":bool(all(checks.values())),
            "checks":checks,
            "delta_f1":float(delta),
            "delta_average_precision":float((next_["average_precision"] or 0)-(prior["average_precision"] or 0)),
            "fold_f1_differences":fold_diffs,
            "non_degrading_folds":int(good),
            "bootstrap":boot,
            "benchmark_role":"OOF research selection only, not production certification"}

def main(root,out,exp00_report):
    d=load_verified(root)
    out=Path(out)
    folder=out/"folds"
    rep=out/"reports";rep.mkdir(exist_ok=True,parents=True)
    arrays,fold_ids,choice_rows,fold_scores,config_digest=load_folds(d,folder)
    scores={fam:score_all(d.y,arrays[fam]["p"],arrays[fam]["pred"])
            for fam in CANDIDATE_FAMILIES}
    safe_json(rep/"exp0102_oof_summary.json",{
        "experiment_ids":["EXP-01","EXP-02"],
        "status":"RESEARCH_ONLY_HISTORICAL_TEST_NOT_USED",
        "validation_protocol":"5 OUTER GroupKFold x 3 INNER GroupKFold",
        "model_selection_has_outer_test_leakage":False,
        "V5_test_score_is_comparable":False,
         "data_hashes":d.hashes,
        "oof_scope":"HEAD_ONLY_OOF_FROZEN_ENCODER_MAY_HAVE_PRIOR_LABEL_EXPOSURE",
        "config_digest":config_digest,
        "samples":len(d.ids),
        "unique_groups":int(len(np.unique(d.groups))),
        "families":scores,
        "fold_scores":fold_scores,
        "limitations":["No independent unseen Gold blind validation",
           "FastTokenizer parity not verified",
          "Frozen upstream embedding encoder training data unavailable; head-only OOF, not full end-to-end independent CV",
          "Groups cover exact normalized prompts/conversation roots, not all semantic near-duplicates",
          "V5 pretrained heads have no auditable per-row training ID manifest"]
    })

    wide=pd.DataFrame({"sample_id":d.ids,"group_id":d.groups,"outer_fold":fold_ids})
    for j,lab in enumerate(LABELS):
        wide["true_"+lab]=d.y[:,j]
        for fam in CANDIDATE_FAMILIES:
            short= fam.split("_")[0].lower() if fam!="INNER_SELECTED" else "inner_selector"
            wide[f"{short}_p_{lab}"]=arrays[fam]["p"][:,j].round(7)
            wide[f"{short}_pred_{lab}"]=arrays[fam]["pred"][:,j]
            wide[f"{short}_th_{lab}"]=arrays[fam]["t"][:,j].round(5)
    wide.to_csv(rep/"exp0102_oof_predictions.csv.gz",index=False,compression="gzip")
    pd.DataFrame(choice_rows).to_csv(rep/"exp0102_outer_fold_inner_choices.csv",index=False)

    per=[]
    for fam in CANDIDATE_FAMILIES:
        for lab,item in scores[fam]["per_label"].items():
            per.append({"family":fam,"label":lab,**item})
    pd.DataFrame(per).to_csv(rep/"exp0102_oof_per_dimension.csv",index=False)

    # Research selection gate compares challengers to OOF F0 baseline; never
    # to the untraceable pre-trained V5 in-sample reference.
    base=FAMILIES[0]
    gates={}
    proposed={}
    for j,lab in enumerate(LABELS):
        gates[lab]={}
        best=base
        for fam in FAMILIES[1:]:
            gate=gate_for_label(
                d.y[:,j],arrays[base]["p"][:,j],arrays[base]["pred"][:,j],
                arrays[fam]["p"][:,j],arrays[fam]["pred"][:,j],d.groups,fold_ids,lab,
                SEED+j*100+FAMILIES.index(fam))
            gates[lab][fam]=gate
            if gate["eligible_for_research_head_upgrade"] and (
                scores[fam]["per_label"][lab]["f1"]>
                scores[best]["per_label"][lab]["f1"]):
                best=fam
        proposed[lab]=best

    safe_json(rep/"exp0102_research_promotion_gates.json",gates)
    exp00=json.loads(Path(exp00_report).read_text(encoding="utf-8"))
    reg={
      "registry_schema_version":"LY_RESEARCH_CHAMPION_REGISTRY_v1",
      "created_by":"EXP-00+EXP-01+EXP-02",
      "as_of_date":"2026-11-10",
      "production_active":{
          "model_id":"LY_V5_CURRENT_20261108",
          "source":"LY_Current_Model_20261108.zip",
          "model_bundle_sha256":exp00["v5_model_bundle_sha256"],
          "status":"PROTECTED_KEEP_NO_AUTOMATIC_REPLACEMENT",
          "legacy_corrected_macro_f1_OLD_170_TEST":exp00["V5_training_provenance"]["corrected_macro_f1_OLD_DATASET"],
          "in_current_oof_comparison":False,
          "reason":"Unknown V5 training IDs; potential overlap; tokenizer parity unresolved"
      },
      "shared_encoder":{
          "original_weights_sha256":exp00["original_v5_weights_sha256"],
          "original_tokenizer_sha256":exp00["original_v5_tokenizer_sha256"],
          "v12_research_spm_sha256":exp00["v12_spm_sha256"],
          "fast_tokenizer_parity":exp00["fast_token_id_parity_status"],
          "max_sequence_length_for_cached_embeddings":128
      },
      "selection_policy":{
          "data":"V12 verified 3037 row development pool only",
          "group_cv":"outer=5 folds, inner=3 folds",
          "base_research_champion":"F0_EMBED_LR",
          "candidate_families":list(FAMILIES),
          "f1_gain_min":0.02,
          "bootstrap_ci_positive_required":True,
          "multimodal_auto_promotion_allowed":False,
          "historical_research_holdout_used_for_selection":False
      },
      "research_champions":{},
      "family_oof_macro_f1":{fam:sc["macro_f1"] for fam,sc in scores.items()},
      "data_provenance":d.hashes,
       "release_eligibility":"BLOCKED_NO_FAST_TOKENIZER_PARITY_NO_NEW_INDEPENDENT_BLIND",
      "frozen_encoder_label_exposure_unknown":True,
      "oof_scope":"HEAD_ONLY_OOF_WITH_FROZEN_SHARED_ENCODER",
      "grouping_scope":"EXACT_NORMALIZED_PROMPT_AND_CONVERSATION_ROOT_NOT_FUZZY_SEMANTIC"
    }
    for lab in LABELS:
        chosen=proposed[lab]
        reg["research_champions"][lab]={
            "family":chosen,
            "status":"RESEARCH_ONLY",
            "selection_basis":"OUTER_OOF_WITH_GUARDRAILS_NOT_BLIND",
            "f0_baseline_oof_f1":scores[base]["per_label"][lab]["f1"],
            "selected_family_oof_f1":scores[chosen]["per_label"][lab]["f1"],
            "OOF_selection_bias_warning":"Winner was selected after comparing OOF families",
            "training_artifact":None,
            "final_fit_threshold":None,
            "reason":("Research challenger passed all pre-registered safeguards"
                      if chosen!=base else "No challenger passed every safeguard"),
            "v5_production_override_allowed":False
        }
    safe_json(rep/"exp0102_champion_registry.json",reg)

    report_md=[
       "# LY EXP-00 / EXP-01 / EXP-02 实际执行报告",
       "",
       "> 当前状态：研究结果，未替换 V5；禁止用已看过的 794 条历史留出集选模型。",
       "",
       f"- 已评估开发集样本：{len(d.ids)}，按原始 Prompt / 对话根构成的分组：{len(np.unique(d.groups))}（未覆盖所有语义近重复）。",
       f"- 评估协议：外层 5 折 GroupKFold，内层 3 折 GroupKFold；折内训练 TF-IDF 和 LR，阈值/融合系数只用内层 OOF。",
       f"- FastTokenizer 逐 Token 校验：**{exp00['fast_token_id_parity_status']}**，暂不允许与 V5 直接混合。",
       "- V5 没有可核验的逐行训练来源，作为生产回退/参考，**不参加 OOF 排名**。",
       "",
       "## 相同开发数据、同一 OOF 口径的结果",
       "",
       "| Model | OOF Macro-F1 | OOF Micro-F1 | Exact Match |",
       "|---|---:|---:|---:|"
    ]
    for fam in CANDIDATE_FAMILIES:
        s=scores[fam]
        report_md.append(f"| {fam} | {s['macro_f1']:.4f} | {s['micro_f1']:.4f} | {s['exact_match']:.4f} |")
    report_md.extend(["","## 各维 OOF F1","",
        "| 标签 | F0 Embedding | F1 Early | F2 Late | 内层选择策略 | 研究保留/升级 |",
        "|---|---:|---:|---:|---:|---|"])
    for lab in LABELS:
        vals=[scores[f]["per_label"][lab]["f1"] for f in CANDIDATE_FAMILIES]
        report_md.append(
            f"| {lab} | {vals[0]:.4f} | {vals[1]:.4f} | {vals[2]:.4f} | {vals[3]:.4f} | {proposed[lab]} |")
    report_md.extend(["","## 门禁与重要限制","",
       "- 所有逐维升级判断以 `exp0102_research_promotion_gates.json` 记录；失败则继续 F0 研究基线。",
       "- `research_champions` 是研究候选清单，不是 V5 的生产替换许可。",
       "- `INNER_SELECTED` 是外层未见样本的选择策略评估，比事后逐维挑 OOF 最高分更稳妥。",
       "- 由于对多个模型家族做选择，最终保留头的 OOF F1 仍有选择偏乐观风险。",
       "- 仅 25 个 Multimodal 开发集正例，拒绝自动晋级，不能声称 90%。",
        "- V5 原训练样本身份无法审计；V12 的 FastTokenizer 等价待核验。",
       "- 冻结的上游 Encoder 是否曾经在这些标签上受监督训练，缺少训练行证明，因此这次仅是**分类头级别**的 OOF，而非整个模型端到端独立交叉验证。",
       "- 旧 794 条研究留出集没有被本次调参/门禁使用；它不是新的独立 Gold 盲测。",
       "",
       "## 复现",
       "查看根目录 README 的命令、SHA 和兼容性限制。"])
    (rep/"EXP000102_实际执行报告.md").write_text("\n".join(report_md)+"\n",encoding="utf-8")
    print(json.dumps({"oof_macro_f1":{fam:round(s["macro_f1"],4) for fam,s in scores.items()},
      "research_champion_family":proposed,
      "production_v5_protected":True,"parity_status":exp00["fast_token_id_parity_status"]},
      ensure_ascii=False,indent=2))
    return reg

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    ap.add_argument("--exp00",required=True,type=Path)
    a=ap.parse_args()
    main(a.root,a.out,a.exp00)
