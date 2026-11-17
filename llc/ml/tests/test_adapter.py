from __future__ import annotations

import unittest
from typing import Any, Dict

from ml.src.task_decomposer.adapter import (
    AdapterError,
    llc_request_to_run_request,
    task_plan_to_task_plans,
)
from ml.src.task_decomposer.validator import validate_plan, validate_run_request


def _direct_plan() -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "request_id": "P001",
        "subtasks": [],
        "direct_task": {
            "subtask_id": "DIRECT",
            "instruction": "解释傅里叶变换。",
            "dimensions": ["math", "knowledge"],
            "dimension_confidence": {"math": 0.8, "knowledge": 0.7},
            "depends_on": [],
            "input_refs": ["original_prompt"],
            "output_type": "text",
        },
    }


def _split_plan() -> Dict[str, Any]:
    return {
        "schema_version": "1.0",
        "request_id": "P002",
        "subtasks": [
            {
                "subtask_id": "T1",
                "instruction": "解释机器学习的基本概念。",
                "dimensions": ["knowledge"],
                "dimension_confidence": {"knowledge": 0.8},
                "depends_on": [],
                "input_refs": ["original_prompt"],
                "output_type": "text",
            },
            {
                "subtask_id": "T2",
                "instruction": "根据 T1 的结果，给出两个实际应用例子。",
                "dimensions": ["reasoning", "knowledge"],
                "dimension_confidence": {"reasoning": 0.7, "knowledge": 0.6},
                "depends_on": ["T1"],
                "input_refs": ["original_prompt", "T1.output"],
                "output_type": "text",
            },
        ],
        "direct_task": {
            "subtask_id": "DIRECT",
            "instruction": "先解释机器学习，然后给出两个例子。",
            "dimensions": ["knowledge", "reasoning"],
            "dimension_confidence": {"knowledge": 0.8, "reasoning": 0.7},
            "depends_on": [],
            "input_refs": ["original_prompt"],
            "output_type": "text",
        },
    }


class AdapterTests(unittest.TestCase):
    def test_llc_request_rejects_material(self) -> None:
        payload = {
            "prompt_id": "P001",
            "original_prompt": "解释机器学习。",
            "input_refs": [{"ref_id": "doc", "content": "material"}],
        }
        with self.assertRaises(AdapterError) as raised:
            llc_request_to_run_request(payload)
        self.assertEqual(raised.exception.code, "MATERIAL_NOT_SUPPORTED")

    def test_llc_request_maps_to_v1_7(self) -> None:
        request = llc_request_to_run_request(
            {"prompt_id": "P001", "original_prompt": "解释机器学习。"}
        )
        validate_run_request(request)
        self.assertEqual(request["request_id"], "P001")
        self.assertEqual(request["constraints"]["max_subtasks"], 4)

    def test_direct_plan_becomes_single_legacy_subtask(self) -> None:
        legacy = task_plan_to_task_plans(_direct_plan(), "解释傅里叶变换。")
        plan = legacy["plans"][0]
        self.assertEqual(plan["prompt_id"], "P001")
        self.assertEqual(plan["planning_method"], "rules_ml")
        self.assertEqual(len(plan["subtasks"]), 1)
        self.assertEqual(plan["subtasks"][0]["step_id"], "T1")
        self.assertEqual(plan["subtasks"][0]["order"], 1)
        self.assertEqual(plan["subtasks"][0]["dimensions"], ["math", "knowledge"])
        self.assertEqual(
            plan["subtasks"][0]["dimension_confidence"],
            {"math": 0.8, "knowledge": 0.7},
        )

    def test_split_plan_maps_dependencies_and_context(self) -> None:
        legacy = task_plan_to_task_plans(_split_plan(), "先解释机器学习，然后给出两个例子。")
        subtasks = legacy["plans"][0]["subtasks"]
        self.assertEqual([task["step_id"] for task in subtasks], ["T1", "T2"])
        self.assertEqual(subtasks[1]["depends_on"], ["T1"])
        self.assertEqual(
            subtasks[1]["context_from"],
            [{"step_id": "T1", "mode": "full_output"}],
        )
        self.assertIn("{{T1.output}}", subtasks[1]["prompt_template"])
        self.assertEqual(
            subtasks[1]["dimension_confidence"],
            {"reasoning": 0.7, "knowledge": 0.6},
        )

    def test_split_task_materializes_original_prompt_input(self) -> None:
        legacy = task_plan_to_task_plans(_split_plan(), "先解释机器学习，然后给出两个例子。")
        prompt = legacy["plans"][0]["subtasks"][0]["prompt_template"]
        self.assertIn("原始用户请求", prompt)
        self.assertIn("先解释机器学习，然后给出两个例子。", prompt)

    def test_original_prompt_whitespace_is_preserved(self) -> None:
        original = "  先解释机器学习，然后给出两个例子。  "
        legacy = task_plan_to_task_plans(_split_plan(), original)
        self.assertIn("原始用户请求：\n" + original, legacy["plans"][0]["subtasks"][0]["prompt_template"])

    def test_empty_original_prompt_is_rejected(self) -> None:
        with self.assertRaises(AdapterError) as raised:
            task_plan_to_task_plans(_split_plan(), "")
        self.assertEqual(raised.exception.code, "INVALID_REQUEST")

    def test_empty_dimensions_fail_closed_instead_of_forging_if(self) -> None:
        plan = _direct_plan()
        plan["direct_task"]["dimensions"] = []
        plan["direct_task"]["dimension_confidence"] = {}
        validate_plan(plan)
        with self.assertRaises(AdapterError) as caught:
            task_plan_to_task_plans(plan, "解释傅里叶变换。")
        self.assertEqual(caught.exception.code, "CLASSIFICATION_EMPTY_OR_UNKNOWN")



if __name__ == "__main__":
    unittest.main()
