"""Main Task Decomposer entrypoint for LY."""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Mapping, Protocol

from .classifier import ClassificationProtocol
from .dag_builder import build_dag
from .schema import SCHEMA_VERSION
from .splitter import SplitResult, generate_split_candidates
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
    ) -> None:
        self.classifier = classifier
        self.splitter = splitter
        self.last_fallback_reason: str | None = None

    def _classify_task(
        self,
        base_task: Dict[str, Any],
    ) -> Dict[str, Any]:
        result = self.classifier.classify(base_task["instruction"])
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
        validate_run_request(request)

        constraints = request["constraints"]
        if not constraints["allow_split"] or constraints["max_subtasks"] < 2:
            self.last_fallback_reason = "split_disabled"
            plan = self._direct_plan(request)
            validate_plan_for_request(plan, request)
            return plan

        if self.splitter is None:
            candidates = generate_split_candidates(
                request["original_prompt"],
                constraints["max_subtasks"],
            )
        else:
            candidates = self.splitter.generate_split_candidates(
                request["original_prompt"],
                constraints["max_subtasks"],
            )
        if len(candidates.instructions) < 2:
            self.last_fallback_reason = "no_reliable_boundary"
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

        return copy.deepcopy(split_plan)


def analyze(request: Mapping[str, Any], classifier: ClassificationProtocol) -> Dict[str, Any]:
    """Convenience function matching the team's analyze(request) signature."""

    return TaskDecomposer(classifier).analyze(request)
