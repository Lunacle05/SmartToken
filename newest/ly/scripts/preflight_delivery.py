"""Inspect the immutable LY release assets without downloading or loading the large model."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import importlib.metadata
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {
    "official_v5": ("ly/models/v5/model_bundle.joblib", "e044c01f98a796ea6a1c0fee3f0ddfdacc57ebd336b4d90b8526a143129b23e7"),
    "candidate_c": ("ly/experiments/shadow_candidates_v3/candidate_c_selective_ab.joblib", "ad75434baac6922657bbf58f3c0a495e88d2b7e1042dc79e6d26faee675d4733"),
    "candidate_b_vectorizer": ("ly/experiments/shadow_candidates_v3/candidate_b_e5_char_tfidf.joblib", "72cb3104ecc16d1c51fe7838469d2eefd97fdcf004eeb66eb4ec5af0ce57ec8c"),
    "best8_v14_bank": ("ly/experiments/best8_v14_v5/research_head_bank_RESEARCH_ONLY.joblib", "fd6fd5fb5299a1e2610747512cc8846dba09da7d74239501fddc4260dd69f7cf"),
    "best8_v5_bundle": ("ly/experiments/best8_v14_v5/v5_model_bundle.joblib", "e044c01f98a796ea6a1c0fee3f0ddfdacc57ebd336b4d90b8526a143129b23e7"),
    "v14_reconstructed_spm": ("ly/experiments/best8_v14_v5/tokenizer_from_json_research.model", "9104bbc7a7761d39b75d18f646ed28359e94d5fa1513000659e874bbb2d79c92"),
    "original_fast_tokenizer": ("ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/tokenizer.json", "6040ba36e3e2f7b2fa6ae076b69d024a08666bea4c345105a32e542900fcc7e7"),
    "original_encoder_weight": ("ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/model.safetensors", "7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7"),
    "data_b_structural_should_split": ("ly/data/models/dataB_600/structural_should_split_bundle.joblib", "6cd2859302d7045dbfd8fa16f47b1f987425ee963b2f83f6c647d61efe13918f"),
    "data_b_gold_independent_boundary": ("ly/data/models/dataB_600/boundary_gold_independent_bundle.joblib", "f239e94222f4402ef32f146953c440ba107e58ee71828b3927c3ae5ec146ae8e"),
}
CONFIG_FILES=("modules.json", "config.json", "config_sentence_transformers.json", "sentence_bert_config.json", "1_Pooling/config.json", "2_Normalize/config.json")

def sha(path: Path) -> str:
    d=hashlib.sha256()
    with path.open("rb") as fp:
        for b in iter(lambda:fp.read(2*1024*1024), b""):
            d.update(b)
    return d.hexdigest()

def preflight(root: Path = ROOT) -> dict:
    checks={}
    for label,(filename,expected) in EXPECTED.items():
        p=root/filename
        actual=sha(p) if p.is_file() else None
        checks[label]={"relative_path":filename,"present":p.is_file(),"expected_sha256":expected,"actual_sha256":actual,"match":actual==expected}
    config_dir=root/"ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model"
    configs={name:(config_dir/name).is_file() for name in CONFIG_FILES}
    packages={p:importlib.util.find_spec(p) is not None for p in ("joblib","numpy","scipy","sklearn","torch","sentence_transformers","sentencepiece","safetensors")}
    assets_valid=all(v["match"] for k,v in checks.items() if k!="original_encoder_weight")
    encoder_assets_valid=checks["original_encoder_weight"]["match"] and all(configs.values())
    encoder_dependencies_valid=packages["sentence_transformers"]
    encoder_ready=encoder_assets_valid and encoder_dependencies_valid
    try:
        sklearn_version = importlib.metadata.version("scikit-learn")
        sklearn_major_minor = tuple(int(part) for part in sklearn_version.split(".")[:2])
    except (importlib.metadata.PackageNotFoundError, ValueError):
        sklearn_version = None
        sklearn_major_minor = (0, 0)
    # All supplied Data B estimators were written using scikit-learn 1.9.1.
    split_model_version_compatible = sklearn_major_minor >= (1, 9)
    if not encoder_assets_valid:
        gate="BLOCKED_MISSING_OR_MODIFIED_ORIGINAL_ENCODER"
    elif not encoder_dependencies_valid:
        gate="ORIGINAL_ENCODER_VERIFIED_DEPENDENCY_MISSING"
    else:
        gate="ORIGINAL_ENCODER_VERIFIED_RUNTIME_DEPENDENCIES_PRESENT"
    return {
        "artifact_gate":"PASS" if assets_valid else "FAIL",
        "encoder_gate":gate,
        "encoder_assets_verified":bool(encoder_assets_valid),
        "run_ready":bool(assets_valid and encoder_ready and split_model_version_compatible),
        "splitter_models_present_and_hash_verified":bool(
            checks["data_b_structural_should_split"]["match"]
            and checks["data_b_gold_independent_boundary"]["match"]
        ),
        "scikit_learn_version":sklearn_version,
        "split_model_version_compatible":split_model_version_compatible,
        "production_model":"v5",
        "research_models":["candidate_c","best8","hybrid_h1"],
        "research_only":True,
        "note":"V5 Encoder and original Data B hashes are checked. run_ready checks dependencies and scikit-learn >=1.9; it does NOT establish successful V5 inference, blind Gold quality or real LLM execution.",
        "checks":checks,"encoder_config_files":configs,"python_packages":packages,
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    p.add_argument("--out",type=Path)
    p.add_argument("--strict-runtime",action="store_true")
    a=p.parse_args()
    report=preflight(a.root)
    raw=json.dumps(report,ensure_ascii=False,indent=2)+"\n"
    print(raw)
    if a.out:
        a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(raw,encoding="utf-8")
    return 2 if report["artifact_gate"]!="PASS" or (a.strict_runtime and not report["run_ready"]) else 0

if __name__=="__main__":
    raise SystemExit(main())
