"""Behavioral tests with explicit classifier/provider doubles, not quality results."""
from __future__ import annotations

import copy
import importlib
import unittest

from ml.src.task_decomposer.schema import DIMENSIONS
from ml.src.task_decomposer.validator import validate_plan_for_request


def request(prompt, **constraints):
    return {"schema_version": "1.0", "request_id": "test-request",
            "original_prompt": prompt,
            "constraints": {"budget_usd": .1, "quality_priority": "balanced",
                            "max_subtasks": 4, "allow_split": True, **constraints},
            "generation": {"temperature": .2, "max_output_tokens": 512}}


class ModelDouble:
    thresholds = {label: .5 for label in DIMENSIONS}
    split_threshold = .5
    boundary_threshold = .5
    metadata = {"test_double": True, "calibration": "none"}

    def __init__(self, *, uncertain=False, learned=False, zeros=False):
        self.inputs = []
        self.uncertain, self.learned, self.zeros = uncertain, learned, zeros

    def score_labels(self, text, context=""):
        self.inputs.append((text, context))
        scores = {label: .05 for label in DIMENSIONS}
        if not self.zeros:
            scores["knowledge"] = .51 if self.uncertain else .95
        return scores

    def score_split(self, prompt):
        return .95 if self.learned else None

    def score_boundary(self, left, right):
        return .95 if self.learned else None


class ProviderDouble:
    def __init__(self, *responses):
        self.responses = list(responses)

    def complete(self, purpose, payload):
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return {"data": copy.deepcopy(response),
                "usage": {"input_tokens": 12, "output_tokens": 8},
                "latency_ms": 2.0, "model": "test-provider", "prompt_sha256": "test"}


def task(instruction, quotes, deps=None, refs=None, constraints=None):
    return {"instruction": instruction, "source_quotes": quotes,
            "depends_on": deps or [], "input_refs": refs or ["original_prompt"],
            "constraints": constraints or []}


def proposal(tasks, final=None, missing=None):
    return {"tasks": tasks, "final_constraints": final or [], "missing_information": missing or []}


class ProposalTests(unittest.TestCase):
    def setUp(self):
        try:
            self.module = importlib.import_module("ml.hybrid.proposal")
        except ModuleNotFoundError:
            self.module = None
        self.assertIsNotNone(self.module, "semantic proposal validation is not implemented")

    def test_implicit_boundaries_and_decimal_protection(self):
        self.assertEqual(self.module.candidate_clauses("读取销售数据，计算增长率，分析原因并写报告。"),
                         ["读取销售数据", "计算增长率", "分析原因并写报告"])
        self.assertEqual(self.module.candidate_clauses("First calculate 2.5. Then explain it."),
                         ["First calculate 2.5", "Then explain it"])

    def test_code_and_quoted_punctuation_stay_together(self):
        self.assertEqual(self.module.candidate_clauses('Explain `x = 1; y = 2`, then print "a,b".'),
                         ['Explain `x = 1; y = 2`', 'then print "a,b"'])

    def test_final_constraint_applies_only_to_sink(self):
        prompt = "先计算2+2；然后解释结果；最后只输出JSON。"
        raw = proposal([task("计算2+2", ["先计算2+2"]),
                        task("解释结果", ["然后解释结果"], ["T1"], ["original_prompt", "T1.output"])],
                       ["只输出JSON"])
        result = self.module.validate_proposal(raw, prompt, 4)
        self.assertNotIn("JSON", result["tasks"][0]["instruction"])
        self.assertIn("JSON", result["tasks"][1]["instruction"])

    def test_excluded_step_cannot_enter_inputs(self):
        prompt = "列出城市；计算数量；只翻译第一步，不使用第二步结果。"
        raw = proposal([task("列出城市", ["列出城市"]),
                        task("计算数量", ["计算数量"], ["T1"], ["original_prompt", "T1.output"]),
                        task("只翻译第一步，不使用第二步结果", ["只翻译第一步，不使用第二步结果"],
                             ["T1", "T2"], ["original_prompt", "T1.output", "T2.output"])])
        with self.assertRaisesRegex(ValueError, "excluded|禁止|excluded_input"):
            self.module.validate_proposal(raw, prompt, 4)

    def test_scheduling_dependency_does_not_force_data_input(self):
        prompt = "列出城市；计算数量；只翻译第一步，不使用第二步结果。"
        raw = proposal([task("列出城市", ["列出城市"]),
                        task("计算数量", ["计算数量"], ["T1"], ["original_prompt", "T1.output"]),
                        task("只翻译第一步，不使用第二步结果", ["只翻译第一步，不使用第二步结果"],
                             ["T1", "T2"], ["original_prompt", "T1.output"])])
        result = self.module.validate_proposal(raw, prompt, 4)
        self.assertEqual(result["tasks"][2]["input_refs"], ["original_prompt", "T1.output"])

    def test_fabricated_source_quote_rejected(self):
        with self.assertRaises(ValueError):
            self.module.validate_proposal(proposal([task("回答", ["不存在的资料"])]), "你好", 4)

    def test_forward_data_reference_rejected(self):
        raw = proposal([task("分析", ["分析"], ["T2"], ["T2.output"]), task("总结", ["总结"])])
        with self.assertRaises(ValueError):
            self.module.validate_proposal(raw, "分析；总结", 4)

    def test_parallel_final_constraint_requires_explicit_merge(self):
        raw = proposal([task("甲", ["甲"]), task("乙", ["乙"])], ["输出JSON"])
        with self.assertRaises(ValueError):
            self.module.validate_proposal(raw, "甲；乙；输出JSON", 4)

    def test_appended_local_and_final_exclusions_are_checked(self):
        prompt = "List cities; Count cities; Translate the first step; do not use the second step"
        for as_final in (False, True):
            with self.subTest(as_final=as_final):
                raw = proposal([task("List cities", ["List cities"]),
                                task("Count cities", ["Count cities"], ["T1"], ["T1.output"]),
                                task("Translate the first step", ["Translate the first step"], ["T1", "T2"],
                                     ["T1.output", "T2.output"], [] if as_final else ["do not use the second step"])],
                               ["do not use the second step"] if as_final else [])
                with self.assertRaisesRegex(ValueError, "excluded"):
                    self.module.validate_proposal(raw, prompt, 4)

    def test_only_first_step_forbids_other_data_but_allows_schedule_dependency(self):
        prompt = "List cities; Count cities; Translate only the first step"
        raw = proposal([task("List cities", ["List cities"]), task("Count cities", ["Count cities"]),
                        task("Translate only the first step", ["Translate only the first step"], ["T1", "T2"],
                             ["T1.output", "T2.output"])])
        with self.assertRaisesRegex(ValueError, "only|excluded"):
            self.module.validate_proposal(raw, prompt, 4)
        raw["tasks"][2]["input_refs"] = ["T1.output"]
        self.assertEqual(self.module.validate_proposal(raw, prompt, 4)["tasks"][2]["depends_on"], ["T1", "T2"])

    def test_only_can_allow_more_than_one_explicit_input(self):
        prompt = "List cities; Count cities; Compare only T1 and T2"
        raw = proposal([task("List cities", ["List cities"]), task("Count cities", ["Count cities"]),
                        task("Compare only T1 and T2", ["Compare only T1 and T2"], ["T1", "T2"],
                             ["T1.output", "T2.output"])])
        self.assertEqual(self.module.validate_proposal(raw, prompt, 4)["tasks"][2]["input_refs"],
                         ["T1.output", "T2.output"])

    def test_explicit_read_of_first_result_requires_its_input(self):
        for instruction in ("Translate the first step output", "Translate the first step", "翻译第一步的城市名", "Explain T1.output"):
            with self.subTest(instruction=instruction):
                prompt = "List cities; Count cities; " + instruction
                raw = proposal([task("List cities", ["List cities"]), task("Count cities", ["Count cities"]),
                                task(instruction, [instruction], ["T2"], ["original_prompt"])])
                with self.assertRaisesRegex(ValueError, "missing_input"):
                    self.module.validate_proposal(raw, prompt, 4)
                raw["tasks"][2]["depends_on"] = ["T1", "T2"]
                raw["tasks"][2]["input_refs"] = ["original_prompt", "T1.output"]
                self.module.validate_proposal(raw, prompt, 4)

    def test_schedule_only_and_direct_mentions_do_not_require_external_output(self):
        instruction = "After the first step finishes, write a greeting"
        prompt = "List cities; " + instruction
        raw = proposal([task("List cities", ["List cities"]), task(instruction, [instruction], ["T1"])])
        self.module.validate_proposal(raw, prompt, 4)
        direct = "List cities then translate the first step output"
        self.module.validate_proposal(proposal([task(direct, [direct])]), direct, 1)

    def test_negated_result_mention_does_not_require_the_forbidden_input(self):
        prompt = "List cities; Do not use the first step output"
        raw = proposal([task("List cities", ["List cities"]),
                        task("Do not use the first step output", ["Do not use the first step output"])])
        self.module.validate_proposal(raw, prompt, 4)

    def test_only_allowlist_does_not_absorb_later_scheduling_reference(self):
        instruction = "Translate only the first step after the second step"
        prompt = "List cities; Count cities; " + instruction
        raw = proposal([task("List cities", ["List cities"]), task("Count cities", ["Count cities"]),
                        task(instruction, [instruction], ["T1", "T2"], ["T1.output", "T2.output"])])
        with self.assertRaisesRegex(ValueError, "excluded"):
            self.module.validate_proposal(raw, prompt, 4)
        raw["tasks"][2]["input_refs"] = ["T1.output"]
        self.module.validate_proposal(raw, prompt, 4)


class PlannerTests(unittest.TestCase):
    def setUp(self):
        try:
            self.module = importlib.import_module("ml.hybrid.planner")
        except ModuleNotFoundError:
            self.module = None
        self.assertIsNotNone(self.module, "hybrid orchestration is not implemented")

    def test_simple_request_uses_ml_without_provider(self):
        req = request("解释光合作用")
        result = self.module.HybridPlanner(ModelDouble()).analyze(req)
        validate_plan_for_request(result["plan"], req)
        self.assertEqual(result["plan"]["subtasks"], [])
        self.assertEqual(result["audit"]["llm_calls"], [])
        self.assertEqual(len(result["audit"]["scores"]["DIRECT"]), 8)

    def test_audit_records_provider_generation_configuration(self):
        provider = ProviderDouble()
        provider.public_config = {"model": "test-provider", "timeout_seconds": 90.0,
                                  "max_tokens": 2048, "reasoning_effort": "none"}
        result = self.module.HybridPlanner(ModelDouble(), provider).analyze(request("解释光合作用"))
        self.assertEqual(result["audit"]["provider_config"]["reasoning_effort"], "none")
        self.assertEqual(result["audit"]["provider_config"]["timeout_seconds"], 90.0)

    def test_implicit_request_calls_parser_then_ml_classifies_each_task(self):
        req = request("读取销售数据，计算增长率")
        models = ModelDouble()
        raw = proposal([task("读取销售数据", ["读取销售数据"]),
                        task("计算增长率", ["计算增长率"], ["T1"], ["original_prompt", "T1.output"])])
        result = self.module.HybridPlanner(models, ProviderDouble(raw)).analyze(req)
        validate_plan_for_request(result["plan"], req)
        self.assertEqual(len(result["plan"]["subtasks"]), 2)
        self.assertEqual(result["audit"]["llm_calls"][0]["purpose"], "decompose")
        contexts = [context for text, context in models.inputs if text == "计算增长率"]
        self.assertIn("计算增长率", contexts)
        self.assertTrue(all("读取销售数据" not in c for c in contexts))

    def test_missing_provider_returns_explicit_review_status(self):
        result = self.module.HybridPlanner(ModelDouble()).analyze(request("分析数据，写出结论"))
        self.assertEqual(result["plan"]["subtasks"], [])
        self.assertEqual(result["audit"]["status"], "needs_review")
        self.assertIn("llm_unavailable", result["audit"]["reasons"])

    def test_implicit_english_actions_require_semantic_review(self):
        result = self.module.HybridPlanner(ModelDouble()).analyze(
            request("Read sales data and calculate the growth rates"))
        self.assertEqual(result["audit"]["status"], "needs_review")
        self.assertIn("llm_unavailable", result["audit"]["reasons"])

    def test_invalid_provider_proposals_exhaust_two_attempts_then_direct(self):
        invalid = proposal([task("伪造", ["不存在"]), task("伪造", ["不存在"])])
        result = self.module.HybridPlanner(ModelDouble(), ProviderDouble(invalid, invalid)).analyze(
            request("计算增长率，解释结果"))
        self.assertEqual(len(result["audit"]["llm_calls"]), 2)
        self.assertEqual(result["plan"]["subtasks"], [])
        self.assertEqual(result["audit"]["status"], "needs_review")
        self.assertEqual(result["audit"]["usage"]["known_output_tokens"], 16)

    def test_repair_receives_the_rejected_proposal_and_validation_error(self):
        invalid = proposal([task("伪造", ["不存在"]), task("伪造", ["不存在"])])
        valid = proposal([task("计算增长率", ["计算增长率"]),
                          task("解释结果", ["解释结果"], ["T1"], ["T1.output"])])
        class RepairProvider:
            def complete(self, purpose, payload):
                repaired = (purpose == "review" and payload.get("prior_proposal") == invalid
                            and bool(payload.get("validation_errors")))
                return {"data": valid if repaired else invalid, "usage": {"input_tokens": 10, "output_tokens": 10}}
        result = self.module.HybridPlanner(ModelDouble(), RepairProvider()).analyze(request("计算增长率，解释结果"))
        self.assertEqual(len(result["plan"]["subtasks"]), 2)
        self.assertEqual(len(result["audit"]["llm_calls"]), 2)

    def test_provider_failures_count_and_usage_stays_unknown(self):
        result = self.module.HybridPlanner(ModelDouble(), ProviderDouble(TimeoutError(), TimeoutError())).analyze(
            request("计算增长率，解释结果"))
        self.assertEqual(len(result["audit"]["llm_calls"]), 2)
        self.assertTrue(result["audit"]["usage"]["has_unknown_usage"])
        self.assertIsNone(result["audit"]["usage"]["total_output_tokens"])

    def test_post_provider_classifier_failure_preserves_billed_attempt(self):
        class FailingModel(ModelDouble):
            def score_labels(self, text, context=""):
                if context:
                    raise RuntimeError("inference failed after provider was billed")
                return super().score_labels(text, context)
        raw = proposal([task("读取销售数据", ["读取销售数据"]),
                        task("计算增长率", ["计算增长率"], ["T1"], ["original_prompt", "T1.output"])])
        result = self.module.HybridPlanner(FailingModel(), ProviderDouble(raw)).analyze(
            request("读取销售数据，计算增长率"))
        self.assertIsNone(result["plan"])
        self.assertEqual(result["audit"]["status"], "failed")
        self.assertEqual(result["audit"]["usage"]["total_output_tokens"], 8)
        self.assertEqual(len(result["audit"]["llm_calls"]), 1)

    def test_allow_split_false_never_emits_a_split(self):
        result = self.module.HybridPlanner(ModelDouble()).analyze(
            request("计算增长率，解释结果", allow_split=False))
        self.assertEqual(result["plan"]["subtasks"], [])
        self.assertEqual(result["audit"]["llm_calls"], [])

    def test_all_zero_labels_are_not_replaced_with_instruction_following(self):
        result = self.module.HybridPlanner(ModelDouble(zeros=True)).analyze(request("你好"))
        self.assertEqual(result["plan"]["direct_task"]["dimensions"], [])

    def test_ml_mode_rejects_untrained_gate(self):
        with self.assertRaisesRegex(ValueError, "trained|artifact|learned"):
            self.module.HybridPlanner(ModelDouble(), mode="ml").analyze(request("分析，解释"))

    def test_ml_mode_uses_learned_boundaries_without_llm(self):
        req = request("读取销售数据，计算增长率")
        result = self.module.HybridPlanner(ModelDouble(learned=True), mode="ml").analyze(req)
        validate_plan_for_request(result["plan"], req)
        self.assertEqual(len(result["plan"]["subtasks"]), 2)
        self.assertEqual(result["audit"]["llm_calls"], [])

    def test_invalid_initial_proposal_returns_direct_for_review(self):
        req = request("List cities; Count cities; Translate {{T4.output}}")
        for mode in ("ml", "hybrid"):
            with self.subTest(mode=mode):
                result = self.module.HybridPlanner(ModelDouble(learned=True), mode=mode).analyze(req)
                self.assertEqual(result["plan"]["subtasks"], [])
                self.assertEqual(result["audit"]["status"], "needs_review")
                self.assertIn("invalid_initial_proposal", result["audit"]["reasons"])

    def test_baseline_retains_existing_decomposer_behavior(self):
        result = self.module.HybridPlanner(ModelDouble(), mode="baseline").analyze(
            request("读取销售数据，计算增长率"))
        self.assertEqual(result["plan"]["subtasks"], [])
        self.assertEqual(result["audit"]["llm_calls"], [])

    def test_llm_mode_uses_explicit_uncalibrated_provider_scores(self):
        raw = proposal([task("解释光合作用", ["解释光合作用"])])
        predictions = {"predictions": [{"task_id": "DIRECT", "scores": {
            label: (.8 if label == "knowledge" else .1) for label in DIMENSIONS}}]}
        result = self.module.HybridPlanner(None, ProviderDouble(raw, predictions), mode="llm").analyze(
            request("解释光合作用"))
        self.assertEqual(result["plan"]["direct_task"]["dimensions"], ["knowledge"])
        self.assertEqual(result["audit"]["confidence_source"], "llm_self_report_uncalibrated")
        self.assertEqual(len(result["audit"]["llm_calls"]), 2)

    def test_missing_information_is_not_ready_for_execution(self):
        raw = proposal([task("分析图片", ["分析图片"])], missing=["图片未提供"])
        result = self.module.HybridPlanner(ModelDouble(), ProviderDouble(raw)).analyze(request("分析图片，解释内容"))
        self.assertEqual(result["audit"]["status"], "needs_input")
        self.assertEqual(result["audit"]["missing_information"], ["图片未提供"])


if __name__ == "__main__":
    unittest.main()
