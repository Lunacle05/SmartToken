"""Main Task Decomposer entrypoint for LY."""

from __future__ import annotations

import copy
from dataclasses import replace
import re
from typing import Any, Dict, List, Mapping, Protocol

from .classifier import ClassificationProtocol
from .dag_builder import build_dag
from .schema import SCHEMA_VERSION
from .material_context import split_material_context
from .splitter import SplitResult, generate_split_candidates, extract_global_constraints
from .validator import TaskPlanValidationError, validate_plan_for_request, validate_run_request


class SplitterProtocol(Protocol):
    def generate_split_candidates(self, prompt: str, max_subtasks: int) -> SplitResult:
        """Return split candidates, or an empty result for Direct."""


class TaskDecomposer:
    """Convert a valid RunRequest into a valid TaskPlan.

    Budget and quality preferences are intentionally ignored here. They are
    optimizer inputs; LY must not decide Direct/Split based on cost.
    """

    def __init__(
        self,
        classifier: ClassificationProtocol,
        splitter: SplitterProtocol | None = None,
        *,
        enable_explicit_mixed: bool = True,
        enable_explicit_parallel_objects: bool = True,
        allow_rule_fallback: bool = True,
    ) -> None:
        self.classifier = classifier
        self.splitter = splitter
        self.enable_explicit_mixed = enable_explicit_mixed
        self.enable_explicit_parallel_objects = enable_explicit_parallel_objects
        self.allow_rule_fallback = allow_rule_fallback
        self.last_plan_strategy = "original"
        self.last_fallback_reason: str | None = None

    # Opt-in, conservative syntax only. These changes do not alter classifier
    # weights or thresholds. Validated source transport is separated from
    # intent; ordinary unwrapped user text keeps its classifier input contract.
    _PARALLEL_OBJECT_RE = re.compile(
        r"^\s*(?:同时|分别)?\s*(?P<action>总结|分析|翻译|提取|检查|解释)"
        r"(?P<first>[^，。；;和与]+?)(?:和|与)(?P<second>[^，。；;]+?)"
        r"，分别(?P<tail>输出|给出|列出|生成)[^。！!?？]+[。！!?？]?\s*$"
    )
    _MIXED_RE = re.compile(
        r"^\s*(?:先|首先|第一步)\s*(?P<first>.+?)\s*[,，;；]\s*"
        r"(?:然后|接着|其次|第二步)\s*(?:同时|分别)\s*(?P<middle>.+?)\s*[,，;；]\s*"
        r"(?:最后|最终|第三步)\s*(?P<last>.+?)\s*[。.!！]?\s*$", re.S
    )
    _MIXED_ACTIONS = ("翻译", "计算", "分析", "提取", "识别", "总结", "检查", "生成", "写", "绘制", "整理", "查询", "统计", "校验", "转写", "概括")
    # A model can cut a connective away from its action.  Do not confuse the
    # mathematical noun "(1到100)的和/之和" with a trailing conjunction; and
    # \b avoids matching English "or" inside "for", "before" etc.
    _INCOMPLETE_TAIL_RE = re.compile(
        r"(?:并(?:在|且|与)?|(?<![的之])和|与|以及|并且|或者|\b(?:and|or|before|after)\b)\s*$", re.I
    )
    # Only an unambiguous two-stage sequence can override a negative ML split
    # decision.  Never fall back to rule splitting because of a lone "再" or
    # "并且" in ordinary chat (e.g. 再吃一份冰淇淋).
    _STRONG_SEQUENCE_RE = re.compile(
        r"(?:先|首先|第一步)[^。！？.!?\n]{2,}?[，,；;]\s*(?:然后|接着|其次|最后|第二步)"
        r"|\bfirst\b[^.!?\n]{2,}?,\s*(?:\bthen\b|\bnext\b|\bfinally\b)", re.I
    )

    def _explicit_parallel_instructions(self, prompt: str) -> list[str] | None:
        match = self._PARALLEL_OBJECT_RE.fullmatch(prompt)
        if not match:
            return None
        first, second = match.group("first").strip(), match.group("second").strip()
        if not first or not second or first == second:
            return None
        tail = re.search(r"，分别(?P<tail>.+?)[。！!?？]?\s*$", prompt)
        if not tail:
            return None
        action = match.group("action")
        return [f"{action}{first}，{tail.group('tail').strip()}", f"{action}{second}，{tail.group('tail').strip()}"]

    def _explicit_mixed_instructions(self, prompt: str) -> list[str] | None:
        match = self._MIXED_RE.fullmatch(prompt)
        if not match:
            return None
        branches = re.split(r"\s*(?:和|与|以及|并且)\s*", match.group("middle"), maxsplit=1)
        if len(branches) != 2 or not all(any(a in b for a in self._MIXED_ACTIONS) for b in branches):
            return None
        chunks = [match.group("first").strip(), branches[0].strip(), branches[1].strip(), match.group("last").strip()]
        if not all(chunks):
            return None
        constraints = extract_global_constraints(prompt)
        if constraints:
            chunks[-1] += "（全局约束：" + "；".join(constraints) + "）"
        return chunks

    def _explicit_plan(self, request: Mapping[str, Any], chunks: list[str],
                       kind: str) -> Dict[str, Any]:
        if kind == "parallel":
            deps = [[], []]
        else:
            deps = [[], ["T1"], ["T1"], ["T2", "T3"]]
        subtasks=[]
        for index, (instruction, parents) in enumerate(zip(chunks, deps), start=1):
            task={"subtask_id": f"T{index}", "instruction": instruction,
                  "depends_on": parents.copy(),
                  "input_refs": ["original_prompt"] + [f"{p}.output" for p in parents]}
            subtasks.append(self._classify_task(task))
        plan=self._direct_plan(request)
        plan["subtasks"]=subtasks
        validate_plan_for_request(plan, request)
        return plan

    def _classify_task(
        self,
        base_task: Dict[str, Any],
    ) -> Dict[str, Any]:
        intent = split_material_context(base_task["instruction"]).analysis_prompt
        result = self.classifier.classify(intent)
        dimensions = result.get("dimensions", [])
        confidence = result.get("dimension_confidence", {})
        return {
            **base_task,
            "dimensions": list(dimensions),
            "dimension_confidence": dict(confidence),
            "output_type": "text",
        }

    def _direct_plan(
        self,
        request: Mapping[str, Any],
    ) -> Dict[str, Any]:
        direct_task = self._classify_task(
            {
                "subtask_id": "DIRECT",
                "instruction": request["original_prompt"],
                "depends_on": [],
                "input_refs": ["original_prompt"],
            }
        )
        return {
            "schema_version": SCHEMA_VERSION,
            "request_id": request["request_id"],
            "subtasks": [],
            "direct_task": direct_task,
        }

    def analyze(self, request: Mapping[str, Any]) -> Dict[str, Any]:
        self.last_fallback_reason = None
        self.last_plan_strategy = "direct"
        validate_run_request(request)

        constraints = dict(request["constraints"])
        # Automatic mode imposes no manual task-count ceiling. A source-text
        # split cannot contain more nonempty spans than source characters.
        if constraints["max_subtasks"] is None:
            constraints["max_subtasks"] = max(1, len(split_material_context(request["original_prompt"]).analysis_prompt))
        if not constraints["allow_split"] or constraints["max_subtasks"] < 2:
            self.last_fallback_reason = "split_disabled"
            plan = self._direct_plan(request)
            validate_plan_for_request(plan, request)
            return plan

        material_context = split_material_context(request["original_prompt"])
        prompt_text = material_context.analysis_prompt
        # ML FIRST: the trained should_split + boundary estimators are invoked
        # before any rule grammar can create a plan.  Only if they yield no
        # usable boundaries is a narrow, auditable rule fallback considered.
        if self.splitter is None:
            candidates = generate_split_candidates(prompt_text, constraints["max_subtasks"])
            source = "rule_split"
        else:
            candidates = self.splitter.generate_split_candidates(prompt_text, constraints["max_subtasks"])
            source = "ml_split"
            if self.allow_rule_fallback and len(candidates.instructions) < 2 and self._STRONG_SEQUENCE_RE.search(prompt_text):
                rule = generate_split_candidates(prompt_text, constraints["max_subtasks"])
                if len(rule.instructions) >= 2:
                    candidates = rule
                    source = "rule_fallback_explicit_sequence"

        if material_context.validated and candidates.source_spans:
            spans = list(candidates.source_spans)
            spans[-1] = (spans[-1][0], len(request["original_prompt"]))
            candidates = replace(candidates, source_spans=spans)

        # Separately trained research splitters can supply a complete graph.
        # Validate before grammar repair: order-only edges intentionally omit
        # .output input_refs, and a mixed graph must not be flattened to a chain.
        if candidates.dependencies is not None or candidates.input_refs is not None:
            count = len(candidates.instructions)
            if (count < 2 or candidates.dependencies is None or candidates.input_refs is None
                    or len(candidates.dependencies) != count or len(candidates.input_refs) != count):
                self.last_fallback_reason = "explicit_candidate_graph_incomplete"
                return self._direct_plan(request)
            plan = self._direct_plan(request)
            plan["subtasks"] = [self._classify_task({
                "subtask_id": f"T{i + 1}", "instruction": instruction,
                "depends_on": list(candidates.dependencies[i]),
                "input_refs": list(candidates.input_refs[i]),
            }) for i, instruction in enumerate(candidates.instructions)]
            try:
                validate_plan_for_request(plan, request)
            except TaskPlanValidationError:
                self.last_fallback_reason = "explicit_candidate_graph_invalid"
                return self._direct_plan(request)
            self.last_plan_strategy = "learned_explicit_graph"
            return plan

        # The historical model does not predict DAG edges. Strict grammars can
        # repair parallel/fork-join *edges* without attributing them to ML.
        # These structures are also a transparent high-precision rule fallback
        # if the ML boundary detector missed the same surface syntax.
        grammar_fallback_allowed = (self.splitter is None or self.allow_rule_fallback
                                    or len(candidates.instructions) >= 2)
        if self.enable_explicit_parallel_objects and grammar_fallback_allowed:
            chunks = self._explicit_parallel_instructions(prompt_text)
            if chunks:
                try:
                    result = self._explicit_plan(request, chunks, "parallel")
                except TaskPlanValidationError:
                    self.last_fallback_reason = "parallel_candidate_invalid"
                else:
                    self.last_plan_strategy = (
                        "ml_split_plus_explicit_parallel_dag" if source == "ml_split" and len(candidates.instructions) >= 2
                        else "rule_fallback_explicit_parallel" if self.splitter is not None
                        else "explicit_parallel_objects"
                    )
                    return result
        if self.enable_explicit_mixed and grammar_fallback_allowed and constraints["max_subtasks"] >= 4:
            chunks = self._explicit_mixed_instructions(prompt_text)
            if chunks:
                try:
                    result = self._explicit_plan(request, chunks, "mixed")
                except TaskPlanValidationError:
                    self.last_fallback_reason = "mixed_candidate_invalid"
                else:
                    self.last_plan_strategy = (
                        "ml_split_plus_explicit_mixed_dag" if source == "ml_split" and len(candidates.instructions) >= 2
                        else "rule_fallback_explicit_mixed" if self.splitter is not None
                        else "explicit_mixed_fork_join"
                    )
                    return result

        # Mixed sequential + parallel cues without a validated fork/join pattern
        # must not be forced into a misleading single chain (or all-parallel DAG).
        # Returning Direct is safer than a valid-but-semantically-false DAG.
        has_sequence = bool(re.search(r"(?:先|首先|然后|接着|最后|第[一二三四]步|\b(?:first|then|finally)\b)", prompt_text, re.I))
        has_parallel = bool(re.search(r"(?:同时|分别|\b(?:meanwhile|in parallel)\b)", prompt_text, re.I))
        if has_sequence and has_parallel:
            self.last_fallback_reason = "mixed_dependencies_not_confident"
            plan = self._direct_plan(request)
            validate_plan_for_request(plan, request)
            return plan

        if len(candidates.instructions) < 2:
            self.last_fallback_reason = "no_reliable_boundary"
            plan = self._direct_plan(request)
            validate_plan_for_request(plan, request)
            return plan

        if any(
            not instruction.strip()
            or self._INCOMPLETE_TAIL_RE.search(
                re.split(r"(?:（全局约束：| \(Global constraints:)", instruction, maxsplit=1)[0].strip()
            )
            for instruction in candidates.instructions
        ):
            self.last_fallback_reason = "split_contains_incomplete_fragment"
            plan = self._direct_plan(request)
            validate_plan_for_request(plan, request)
            return plan

        # "并分别" normally applies a shared output requirement to distinct
        # objects. Without a recognized object structure, making a parallel
        # DAG from the surrounding verbs would silently change user intent.
        if re.search(r"同时.+?并分别", prompt_text, re.S):
            self.last_fallback_reason = "parallel_objects_not_confident"
            plan = self._direct_plan(request)
            validate_plan_for_request(plan, request)
            return plan

        relation_tasks = build_dag(candidates.instructions, candidates.parallel)
        subtasks: List[Dict[str, Any]] = []
        for task in relation_tasks:
            subtasks.append(self._classify_task(task))

        direct_task = self._classify_task(
            {
                "subtask_id": "DIRECT",
                "instruction": request["original_prompt"],
                "depends_on": [],
                "input_refs": ["original_prompt"],
            }
        )
        split_plan = {
            "schema_version": SCHEMA_VERSION,
            "request_id": request["request_id"],
            "subtasks": subtasks,
            "direct_task": direct_task,
        }

        try:
            validate_plan_for_request(split_plan, request)
        except TaskPlanValidationError:
            # Invalid candidate plans are never emitted. Conservative Direct
            # fallback is the only safe user-visible behavior in v0.1.
            self.last_fallback_reason = "candidate_failed_validation"
            plan = self._direct_plan(request)
            validate_plan_for_request(plan, request)
            return plan

        self.last_plan_strategy = source
        return copy.deepcopy(split_plan)


def analyze(request: Mapping[str, Any], classifier: ClassificationProtocol) -> Dict[str, Any]:
    """Convenience function matching the team's analyze(request) signature."""

    return TaskDecomposer(classifier).analyze(request)
