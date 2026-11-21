"""Last-mile regression: empty labels, ML first, rule safeguards and DAG repair.

Any stub classifier here is a test double, not a reported eight-label ML score.
"""
from __future__ import annotations

import pytest

from ly.src.task_decomposer.adapter import llc_request_to_run_request, task_plan_to_task_plans
from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.splitter import SplitResult
from ly.src.task_decomposer.validator import validate_plan_for_request


class EmptyClassifier:
    def classify(self, prompt, context=""):
        return {"dimensions": [], "dimension_confidence": {}}


class DeclineSplitter:
    def __init__(self):
        self.calls = 0

    def generate_split_candidates(self, prompt, max_subtasks):
        self.calls += 1
        return SplitResult([], False, [])


def make_request(prompt, **changes):
    request = {"schema_version": "1.0", "request_id": "release-ice-001",
               "original_prompt": prompt,
               "constraints": {"budget_usd": 0.05, "quality_priority": "balanced",
                               "max_subtasks": 4, "allow_split": True},
               "generation": {"temperature": 0.2, "max_output_tokens": 1024}}
    request["constraints"].update(changes)
    return request


@pytest.mark.parametrize("prompt", [
    "我要吃三种口味的冰淇淋",
    "我要吃三种口味的冰淇凌",
    "请推荐三种冰淇淋口味",
    "你好，今天心情怎么样？",
    "I would like three flavors of ice cream",
    "再来一份冰淇淋",
])
def test_general_chat_uses_direct_not_rejection(prompt):
    splitter = DeclineSplitter()
    planner = TaskDecomposer(EmptyClassifier(), splitter=splitter)
    request = make_request(prompt)
    plan = planner.analyze(request)
    validate_plan_for_request(plan, request)
    assert splitter.calls == 1
    assert plan["subtasks"] == []
    assert plan["direct_task"]["instruction"] == prompt
    assert plan["direct_task"]["dimensions"] == []
    legacy = task_plan_to_task_plans(plan, prompt)
    assert len(legacy["plans"][0]["subtasks"]) == 1
    assert legacy["plans"][0]["subtasks"][0]["dimensions"] == []
    assert "instruction_following" not in legacy["plans"][0]["subtasks"][0]["dimensions"]


def test_same_budget_and_generation_reach_canonical_request():
    body = {"prompt_id": "P1", "original_prompt": "我要吃三种口味的冰淇淋",
            "constraints": {"budget_usd": 0.03, "quality_priority": "quality_first",
                            "max_subtasks": 1, "allow_split": False},
            "generation": {"temperature": 0.1, "max_output_tokens": 77}}
    result = llc_request_to_run_request(body)
    assert result["constraints"] == body["constraints"]
    assert result["generation"] == body["generation"]


def test_ml_invoked_before_high_precision_parallel_grammar():
    splitter = DeclineSplitter()
    planner = TaskDecomposer(EmptyClassifier(), splitter=splitter)
    req = make_request("同时总结A文档和B文档，分别输出三个要点。")
    plan = planner.analyze(req)
    validate_plan_for_request(plan, req)
    assert splitter.calls == 1
    assert len(plan["subtasks"]) == 2
    assert all(not t["depends_on"] for t in plan["subtasks"])
    assert planner.last_plan_strategy == "rule_fallback_explicit_parallel"


def test_rule_fallback_can_be_disabled_for_ablation():
    planner = TaskDecomposer(EmptyClassifier(), splitter=DeclineSplitter(), allow_rule_fallback=False)
    plan = planner.analyze(make_request("先整理数据，然后解释结果。"))
    assert plan["subtasks"] == []
    assert planner.last_plan_strategy == "direct"


def test_explicit_sequence_fallback_and_correct_sum_not_connector():
    planner = TaskDecomposer(EmptyClassifier(), splitter=DeclineSplitter())
    plan = planner.analyze(make_request("先用Python计算1到100的和，然后用中文解释结果。"))
    assert len(plan["subtasks"]) == 2
    assert "计算1到100的和" in plan["subtasks"][0]["instruction"]
    assert plan["subtasks"][1]["depends_on"] == ["T1"]
    assert planner.last_plan_strategy == "rule_fallback_explicit_sequence"


def test_english_for_does_not_match_trailing_or():
    planner = TaskDecomposer(EmptyClassifier())
    assert not planner._INCOMPLETE_TAIL_RE.search("cared for")
    assert planner._INCOMPLETE_TAIL_RE.search("this or")


def test_explicit_mixed_dag_is_valid_and_has_fork_join():
    planner = TaskDecomposer(EmptyClassifier(), splitter=DeclineSplitter())
    req = make_request("先识别收据，然后同时翻译内容和计算税额，最后汇总成中文表格。")
    plan = planner.analyze(req)
    validate_plan_for_request(plan, req)
    assert [t["depends_on"] for t in plan["subtasks"]] == [[], ["T1"], ["T1"], ["T2", "T3"]]
    assert plan["subtasks"][-1]["input_refs"] == ["original_prompt", "T2.output", "T3.output"]
    assert planner.last_plan_strategy == "rule_fallback_explicit_mixed"
