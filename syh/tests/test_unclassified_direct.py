"""No 8D positives != invalid request or fabricated model quality."""
from __future__ import annotations

from copy import deepcopy

from syh.src.contracts import validate_inputs
from syh.src.mocks import load
from syh.src.optimizer.costs import CostPolicy
from syh.src.optimizer.routes import rank_routes


def test_no_labels_can_pass_contract_and_cost_only_route_even_with_quality_mode():
    request, plan, models, candidates, predictions = [load(prefix) for prefix in
                                                      ("01_", "02_", "03_", "04_", "05_")]
    plan = deepcopy(plan)
    plan["subtasks"] = []
    plan["direct_task"]["instruction"] = "我要吃三种口味的冰淇淋"
    plan["direct_task"]["dimensions"] = []
    plan["direct_task"]["dimension_confidence"] = {}
    candidates["eligible_models"] = {"DIRECT": candidates["eligible_models"]["DIRECT"]}
    predictions["predictions"] = [p for p in predictions["predictions"] if p["subtask_id"] == "DIRECT"]
    validate_inputs(request, plan, candidates, predictions, models)
    policy = CostPolicy(allow_unknown_quality=False,
                        quality_mode="bottleneck_0_1", quality_source="test")
    view = rank_routes(request, plan, candidates, predictions, models, policy=policy)
    assert view["status"] == "ready"
    assert view["quality_priority_differentiated"] is False
    assert all(item["quality_evidence_status"] == "incomplete" for item in view["routes"])
    assert all(item["estimated_quality"] is None for item in view["routes"])
    assert all(item["steps"][0]["quality_unscored"] for item in view["routes"])
