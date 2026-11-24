"""Restored original Data B artifacts, isolated from V5 Encoder and real Provider calls."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from ly.src.task_decomposer.demo_classifier import DemoRuleClassifier
from ly.src.task_decomposer.ml_splitter import MlSplitter
from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.validator import validate_plan_for_request
from ly.scripts.preflight_delivery import preflight

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "ly/data/models/dataB_600"
ORIGINAL = {
    "structural_should_split_bundle.joblib":
        "6cd2859302d7045dbfd8fa16f47b1f987425ee963b2f83f6c647d61efe13918f",
    "boundary_gold_independent_bundle.joblib":
        "f239e94222f4402ef32f146953c440ba107e58ee71828b3927c3ae5ec146ae8e",
}

def request(prompt: str, index: int = 1, max_subtasks: int = 4):
    return {
        "schema_version": "1.0",
        "request_id": f"restored-data-b-{index}",
        "original_prompt": prompt,
        "constraints": {
            "budget_usd": 10.0, "quality_priority": "balanced",
            "max_subtasks": max_subtasks, "allow_split": True
        },
        "generation": {"temperature": 0.2, "max_output_tokens": 512},
    }

@pytest.fixture(scope="module")
def splitter():
    return MlSplitter(
        BASE / "structural_should_split_bundle.joblib",
        BASE / "boundary_gold_independent_bundle.joblib",
    )

def test_primary_bundles_match_historical_manifest():
    report = preflight(ROOT)
    assert report["checks"]["data_b_structural_should_split"]["match"]
    assert report["checks"]["data_b_gold_independent_boundary"]["match"]
    assert report["splitter_models_present_and_hash_verified"]
    manifest = json.loads((BASE / "RESTORED_ASSETS_20261116.json").read_text(encoding="utf-8"))
    for name,expected in ORIGINAL.items():
        assert hashlib.sha256((BASE/name).read_bytes()).hexdigest() == expected
        assert manifest["assets"][name]["historical_sha256_verified"]

def test_trained_models_load_and_return_probabilities(splitter):
    assert splitter.provenance == "HISTORICAL_REGISTERED_DATA_B_SHA256_VERIFIED"
    assert 0.0 <= splitter._should_split_probability("首先收集销售数据，然后计算增长率，最后总结。") <= 1.0
    assert isinstance(splitter._should_split("首先收集销售数据，然后计算增长率，最后总结。"), bool)

@pytest.mark.parametrize("index,prompt,expected_count,expected_refs", [
    (1, "写一篇关于人工智能的中文短文。", 0, []),
    (2, "首先收集销售数据，然后计算增长率，最后用中文总结。", 3,
        [[], ["T1"], ["T2"]]),
    (3, "同时总结A文档和B文档，分别输出三个要点。", 2,
        [[], []]),
    (4, "先识别收据，然后同时翻译内容和计算税额，最后汇总成中文表格。", 4,
        [[], ["T1"], ["T1"], ["T2", "T3"]]),
    (5, "分析客户反馈，生成报告，并在最后提出三条改进建议。", 0, []),
    (6, "同时检查两个仓库的测试并分别给出三个问题。", 0, []),
])
def test_restored_model_produces_safe_canonical_taskplan(splitter,index,prompt,expected_count,expected_refs):
    planner = TaskDecomposer(DemoRuleClassifier(),splitter=splitter)
    r = request(prompt, index)
    plan = planner.analyze(r)
    validate_plan_for_request(plan,r)
    assert len(plan["subtasks"]) == expected_count
    assert [t["depends_on"] for t in plan["subtasks"]] == expected_refs
    assert plan["direct_task"]["subtask_id"] == "DIRECT"
    assert plan["direct_task"]["instruction"] == prompt

def test_sequential_cue_is_not_executed_as_part_of_first_task(splitter):
    planner = TaskDecomposer(DemoRuleClassifier(),splitter=splitter)
    r=request("先获取新闻，再做事实核查，最后把结果写成简报。",7)
    plan=planner.analyze(r)
    validate_plan_for_request(plan,r)
    assert plan["subtasks"][0]["instruction"].startswith("获取新闻")

def test_alternative_text_pair_loads_but_is_not_claimed_as_frozen(splitter):
    alt = MlSplitter(BASE/"should_split_bundle.joblib",BASE/"boundary_bundle.joblib")
    assert alt.provenance != "HISTORICAL_REGISTERED_DATA_B_SHA256_VERIFIED"
    assert 0 <= alt._should_split_probability("先收集数据，然后分析。") <= 1

def test_uploaded_prediction_parquet_is_preserved_but_not_trusted_gold():
    p = ROOT/"ly/data/eval/uploaded_test_predictions_dataB.parquet"
    assert p.read_bytes().startswith(b"PAR1")
    assert p.read_bytes().endswith(b"PAR1")
    manifest = json.loads((BASE/"RESTORED_ASSETS_20261116.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(p.read_bytes()).hexdigest() == manifest["uploaded_test_predictions"]["sha256"]
