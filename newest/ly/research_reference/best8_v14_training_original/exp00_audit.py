#!/usr/bin/env python3
"""EXP-00: audit provenance, fast-Tokenizer-vs-SPM parity, and production compatibility.

No counterfeit "fast" tokenization: if `tokenizers` isn't installed, parity BLOCKS.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
import warnings
import zipfile
from pathlib import Path

import sentencepiece as spm
from ly_exp_common import load_verified, safe_json, sha256_file

DEFAULT_SAMPLES = [
    ("EN", "Summarize this report in 3 bullet points."),
    ("ZH", "请给出一个计算复利的 Python 示例，并解释结果。"),
    ("ZH_EN", "Translate 我喜欢机器学习 into English, please."),
    ("JA", "東京の天気を日本語で説明してください。"),
    ("DE", "Bitte erkläre, warum dieses Verfahren funktioniert."),
    ("FR", "Résumez ce texte en deux phrases."),
    ("CODE", "def solve(x):\n    return x**2 + 1\n# O(n log n)"),
    ("JSON", '{"a": 1, "note": "说你好 👋", "valid": true}'),
    ("URL", "https://example.com/page?q=数据&lang=ja"),
    ("EMOJI", "🏖️✨  🧠🤖 🇨🇳🇺🇸 — café naïve"),
    ("SPACES", "  Lots  of   whitespace\nand\tTabs"),
    ("NEWLINES", "Line1\nLine2\n\nLine3"),
    ("SPECIAL", "<s> hello </s> <pad> <unk> [CLS]"),
    ("LONG", ("理由、比较、计算、验证与执行。Reasoning and knowledge. " * 80)),
]
SAMPLE_MAX_LENGTH=128

def zip_member_sha(z, member):
    h=hashlib.sha256()
    with z.open(member) as f:
        for data in iter(lambda:f.read(1<<20),b""):
            h.update(data)
    return h.hexdigest()

def check_layout(original: dict, sp):
    model=original["model"]
    special={(0,"<s>"),(1,"<pad>"),(2,"</s>"),(3,"<unk>")}
    checks={
        "tokenizer_model_unigram":model.get("type")=="Unigram",
        "vocab_size_matches_spm":len(model["vocab"])==sp.get_piece_size(),
        "special_token_ids_match":all(sp.id_to_piece(i)==v for i,v in special),
        "normalizer_precompiled":original.get("normalizer",{}).get("type")=="Precompiled",
        "postprocessor_template":original.get("post_processor",{}).get("type")=="TemplateProcessing",
        "pretokenizer_defined":original.get("pre_tokenizer",{}).get("type")=="Sequence",
        "padding_disabled_in_source":original.get("padding") is None,
    }
    return checks

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",type=Path,required=True)
    ap.add_argument("--v5-zip",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    data=load_verified(args.root)
    args.out.mkdir(parents=True,exist_ok=True)
    original_file=args.root/"source_originals"/"tokenizer.json"
    spm_file=args.root/"tokenizer_from_json_research.model"
    manifest=json.loads((args.root/"output"/"embedding_source_manifest.json").read_text())
    tok_obj=json.loads(original_file.read_text(encoding="utf-8"))
    sp=spm.SentencePieceProcessor(model_file=str(spm_file))

    with zipfile.ZipFile(args.v5_zip) as z:
        prefix="LY_Current_Model_20261108/"
        original_tok_zip_sha=zip_member_sha(z,prefix+"embedding_model/tokenizer.json")
        v5_weights_zip_sha=zip_member_sha(z,prefix+"embedding_model/model.safetensors")
        model_info=json.loads(z.read(prefix+"metrics_corrected_v1.json"))
        raw_info=json.loads(z.read(prefix+"metrics.json"))
        tokenizer_config=json.loads(z.read(prefix+"embedding_model/tokenizer_config.json"))
        original_bundle_sha=zip_member_sha(z,prefix+"model_bundle.joblib")
    original_sha=sha256_file(original_file)
    check=check_layout(tok_obj,sp)
    original_tokenizer_matches_v5=(original_sha==original_tok_zip_sha==manifest.get("tokenizer_sha256"))
    original_weights_match_v5=(v5_weights_zip_sha==manifest.get("weight_sha256"))
    spm_matches_manifest=(sha256_file(spm_file)==manifest.get("tokenizer_model_sha256"))
    report={
        "experiment":"EXP-00",
        "classification":"RESEARCH_ONLY",
        "data_rows_verified":3831,
        "development_rows":3037,
        "historical_research_rows_not_used_for_selection":794,
        "original_v5_tokenizer_sha256":original_tok_zip_sha,
        "original_tokenizer_source_sha256":original_sha,
        "original_v5_weights_sha256":v5_weights_zip_sha,
        "v5_model_bundle_sha256":original_bundle_sha,
        "v12_spm_sha256":sha256_file(spm_file),
        "original_tokenizer_matches_v5_and_manifest":original_tokenizer_matches_v5,
        "original_weights_match_v5_and_manifest":original_weights_match_v5,
        "spm_matches_manifest":spm_matches_manifest,
        "source_layout_checks":check,
        "V5_tokenizer_max_length":int(tokenizer_config.get("model_max_length",0)),
        "V12_embedding_max_length":int(manifest["max_length"]),
        "V5_training_overlap_proven":None,
        "frozen_encoder_training_row_ids_available":False,
        "frozen_encoder_supervised_label_exposure_unknown":True,
        "end_to_end_model_oof_independence_verified":False,
        "V5_training_provenance":{
            "training_data_version_in_bundle":"external_reviewed_v1 (source bundle, no training row ID manifest)",
            "test_rows_from_corrected_report":model_info.get("test_rows"),
            "corrected_macro_f1_OLD_DATASET":model_info.get("overall",{}).get("macro",{}).get("f1"),
            "original_report_macro_f1_NOT_COMPARABLE":raw_info.get("test_overall",{}).get("macro",{}).get("f1"),
            "training_ids_available":False,
            "decision":"V5_REFERENCE_ONLY_NO_OOF_PROMOTION"
        },
        "fast_tokenizer_package_available":False,
        "fast_token_id_parity_verified":False,
        "fast_token_id_parity_status":"BLOCKED",
        "fast_token_id_parity_reason":None,
        "production_head_mixing_allowed":False,
        "research_cache_usable_if_provenance_checks_pass":False,
        "data_hashes":data.hashes,
        "sample_count":len(DEFAULT_SAMPLES)
    }
    if not all([original_tokenizer_matches_v5,original_weights_match_v5,spm_matches_manifest,*check.values()]):
        raise ValueError("Tokenizer/weight provenance or structural audit failed: "+json.dumps(report))
    report["research_cache_usable_if_provenance_checks_pass"]=True
    samples=[]
    try:
        from tokenizers import Tokenizer
        fast=Tokenizer.from_file(str(original_file))
        # Original JSON's TemplateProcessing adds BOS/EOS; truncate with the
        # SAME max length used by V12, including special tokens.
        fast.enable_truncation(max_length=SAMPLE_MAX_LENGTH)
        report["fast_tokenizer_package_available"]=True
        mismatches=0
        for tag,txt in DEFAULT_SAMPLES:
            fast_encoding=fast.encode(txt,add_special_tokens=True)
            fast_ids=fast_encoding.ids
            sp_ids=[0]+sp.encode(txt,out_type=int)[:SAMPLE_MAX_LENGTH-2]+[2]
            ok=fast_ids==sp_ids
            mismatches+=not ok
            samples.append({"id":tag,"length":len(txt),"match":ok,
                            "fast_ids":fast_ids,"reconstructed_spm_ids":sp_ids})
        report["fast_token_id_parity_verified"]=mismatches==0
        report["fast_token_id_parity_status"]="PASS" if mismatches==0 else "FAIL"
        report["fast_token_id_parity_mismatch_count"]=mismatches
        report["fast_token_id_parity_reason"]=(
            None if mismatches==0 else "FastTokenizer differs on representative strings"
        )
    except ImportError:
        report["fast_token_id_parity_reason"]=(
            "Python package `tokenizers` is unavailable. "
            "Only original JSON/SPM structure and hashes were verified, NOT token-ID parity."
        )
        for tag,txt in DEFAULT_SAMPLES:
            ids=[0]+sp.encode(txt,out_type=int)[:SAMPLE_MAX_LENGTH-2]+[2]
            samples.append({"id":tag,"length":len(txt),"fast_ids":None,
                            "reconstructed_spm_ids":ids,"match":None,
                            "status":"FAST_TOKENIZER_UNAVAILABLE"})
    except Exception as exc:
        report["fast_token_id_parity_status"]="ERROR"
        report["fast_token_id_parity_reason"]=f"{type(exc).__name__}: {str(exc)[:300]}"
    # Fast ID equivalence on samples alone does not prove full model preprocessing
    # parity (V5 512 / V12 128 max length and future prompt/context variants).
    report["production_head_mixing_allowed"]=False
    safe_json(args.out/"exp00_tokenizer_parity_audit.json",report)
    safe_json(args.out/"exp00_token_id_samples.json",samples)
    safe_json(args.out/"exp00_v5_reference.json",report["V5_training_provenance"])
    print(json.dumps({k:report[k] for k in (
        "original_tokenizer_matches_v5_and_manifest",
        "original_weights_match_v5_and_manifest",
        "spm_matches_manifest","fast_token_id_parity_status",
        "production_head_mixing_allowed","V5_training_provenance")},
        indent=2,ensure_ascii=False))
    return 0

if __name__=="__main__":
    sys.exit(main())
