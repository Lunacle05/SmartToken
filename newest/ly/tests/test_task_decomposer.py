from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path
from typing import Any, Dict

from ly.src.task_decomposer.decomposer import TaskDecomposer
from ly.src.task_decomposer.splitter import extract_global_constraints, generate_split_candidates
from ly.src.task_decomposer.validator import (
    TaskPlanValidationError,
    validate_plan,
    validate_plan_for_request,
    validate_run_request,
)


class StaticClassifier:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def classify(self, text: str, context: str = "") -> Dict[str, Any]:
        self.calls.append(text)
        dimensions = []
        if "Python" in text or "代码" in text or "code" in text.lower():
            dimensions.append("coding")
        if "计算" in text or "增长率" in text or "math" in text.lower():
            dimensions.append("math")
        if "解释" in text or "总结" in text or "explain" in text.lower():
            dimensions.append("reasoning")
        if "中文" in text or "Chinese" in text.lower():
            dimensions.append("multilingual")
        if "两条" in text or "建议" in text:
            dimensions.append("instruction_following")
        confidence = {dimension: 0.9 for dimension in dimensions}
        return {"dimensions": dimensions, "dimension_confidence": confidence}


def request(
    prompt: str,
    *,
    allow_split: bool = True,
    max_subtasks: int = 4,
) -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "request_id": "req-test",
        "original_prompt": prompt,
        "constraints": {
            "budget_usd": 0.1,
            "quality_priority": "balanced",
            "max_subtasks": max_subtasks,
            "allow_split": allow_split,
        },
        "generation": {"temperature": 0.2, "max_output_tokens": 1024},
    }


class RunRequestValidationTests(unittest.TestCase):
    def test_valid_request_passes(self) -> None:
        validate_run_request(request("hello"))

    def test_extra_fields_rejected(self) -> None:
        value = request("hello")
        value["unexpected"] = 1
        with self.assertRaises(TaskPlanValidationError) as raised:
            validate_run_request(value)
        self.assertIn("unexpected fields", "; ".join(raised.exception.errors))

    def test_invalid_budget_and_generation_rejected(self) -> None:
        value = request("hello")
        value["constraints"]["budget_usd"] = -1
        value["generation"]["temperature"] = 3
        with self.assertRaises(TaskPlanValidationError) as raised:
            validate_run_request(value)
        self.assertEqual(len(raised.exception.errors), 2)


class SplitterTests(unittest.TestCase):
    def test_chinese_sequence_split(self) -> None:
        prompt = "先写Python计算增长率，然后用中文解释结果，最后给出两条建议。"
        result = generate_split_candidates(prompt, 4)
        self.assertEqual(len(result.instructions), 3)
        self.assertFalse(result.parallel)
        self.assertIn("用中文", result.global_constraints)
        self.assertNotIn("然后", result.instructions[0])
        self.assertTrue(result.instructions[1].startswith("用中文解释结果"))

    def test_parallel_split(self) -> None:
        prompt = "同时总结A文档和B文档，分别输出两个要点。"
        result = generate_split_candidates(prompt, 4)
        self.assertTrue(result.parallel)
        self.assertGreaterEqual(len(result.instructions), 2)

    def test_over_limit_merges_instead_of_dropping(self) -> None:
        prompt = "第一步A，第二步B，第三步C，第四步D，第五步E"
        result = generate_split_candidates(prompt, 4)
        self.assertEqual(len(result.instructions), 4)
        self.assertIn("E", result.instructions[-1])

    def test_constraints_are_not_tasks(self) -> None:
        constraints = extract_global_constraints("请用中文回答，输出不超过200字。")
        self.assertTrue(constraints)


class DecomposerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.classifier = StaticClassifier()
        self.decomposer = TaskDecomposer(self.classifier)

    def test_allow_split_false_returns_direct(self) -> None:
        plan = self.decomposer.analyze(
            request("先写A，然后写B，最后写C。", allow_split=False)
        )
        validate_plan(plan)
        self.assertEqual(plan["subtasks"], [])
        self.assertEqual(plan["direct_task"]["subtask_id"], "DIRECT")

    def test_simple_prompt_returns_direct(self) -> None:
        plan = self.decomposer.analyze(request("解释傅里叶变换。"))
        self.assertEqual(plan["subtasks"], [])

    def test_complex_prompt_returns_valid_split(self) -> None:
        prompt = "先写Python计算增长率，然后用中文解释结果，最后给出两条建议。"
        plan = self.decomposer.analyze(request(prompt))
        validate_plan(plan)
        self.assertEqual(len(plan["subtasks"]), 3)
        self.assertEqual(plan["subtasks"][1]["depends_on"], ["T1"])
        self.assertEqual(
            plan["subtasks"][2]["input_refs"],
            ["original_prompt", "T2.output"],
        )
        self.assertEqual(plan["direct_task"]["instruction"], prompt)

    def test_generated_split_never_exceeds_limit(self) -> None:
        prompt = "第一步A，第二步B，第三步C，第四步D，第五步E"
        plan = self.decomposer.analyze(request(prompt, max_subtasks=2))
        self.assertEqual(len(plan["subtasks"]), 2)


class TaskPlanValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.classifier = StaticClassifier()
        self.decomposer = TaskDecomposer(self.classifier)
        self.request = request("先写A，然后写B。")
        self.plan = self.decomposer.analyze(self.request)

    def test_valid_generated_plan_passes(self) -> None:
        validate_plan_for_request(self.plan, self.request)

    def test_cycle_rejected(self) -> None:
        plan = copy.deepcopy(self.plan)
        if not plan["subtasks"]:
            self.skipTest("splitter returned Direct")
        plan["subtasks"][0]["depends_on"] = ["T2"]
        with self.assertRaises(TaskPlanValidationError):
            validate_plan(plan)

    def test_invalid_input_ref_rejected(self) -> None:
        plan = copy.deepcopy(self.plan)
        if not plan["subtasks"]:
            self.skipTest("splitter returned Direct")
        plan["subtasks"][1]["input_refs"] = ["T3.output"]
        with self.assertRaises(TaskPlanValidationError):
            validate_plan(plan)

    def test_confidence_mismatch_rejected(self) -> None:
        plan = copy.deepcopy(self.plan)
        task = plan["direct_task"]
        task["dimension_confidence"]["agents"] = 0.9
        with self.assertRaises(TaskPlanValidationError):
            validate_plan(plan)

    def test_one_subtask_rejected(self) -> None:
        plan = copy.deepcopy(self.plan)
        plan["subtasks"] = plan["subtasks"][:1]
        with self.assertRaises(TaskPlanValidationError):
            validate_plan(plan)

    def test_direct_prompt_must_be_preserved(self) -> None:
        plan = copy.deepcopy(self.plan)
        plan["direct_task"]["instruction"] = "changed"
        with self.assertRaises(TaskPlanValidationError):
            validate_plan_for_request(plan, self.request)


if __name__ == "__main__":
    unittest.main()
