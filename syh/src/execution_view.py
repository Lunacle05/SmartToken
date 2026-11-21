"""Minimum-necessary, read-only execution view assembled from *executed* journal.

It deliberately excludes arbitrary raw journal events, full prompts and model
outputs. Prediction estimates are never silently converted into actual Usage.
"""
from __future__ import annotations

from syh.src.contracts import ContractError


def execution_view(service, request_id):
    if service is None:
        raise ContractError("Real service is not configured", "UPSTREAM_NOT_CONFIGURED")
    record = service.run_store.inspect(request_id)
    if record is None:
        raise ContractError("No run with this request ID", "RUN_NOT_FOUND")
    if record["state"] != "finished":
        raise ContractError("Run is not finished", "RUN_IN_PROGRESS")
    result, events = record["result"], record["events"]
    if not isinstance(result, dict):
        raise ContractError("Run result is unavailable", "RUN_IN_PROGRESS")
    plan = next((e["task_plan"] for e in events if e.get("kind") == "task_plan"), None)
    candidates = next((e["candidate_matrix"] for e in events if e.get("kind") == "candidate_matrix"), None)
    prediction = next((e["prediction_matrix"] for e in events if e.get("kind") == "prediction_matrix"), None)
    decision = next((e for e in events if e.get("kind") == "decision"), None)
    for envelope in (plan, candidates, prediction, decision):
        if envelope is not None and envelope.get("request_id") != request_id:
            raise ContractError("Journal ID mismatch", "INVALID_JOURNAL")

    pred_map = {(p["subtask_id"], p["model_id"]): p
                for p in (prediction or {}).get("predictions", [])}
    actual_map = {(r["subtask_id"], r["model_id"]): r
                  for r in result.get("execution_trace", [])}
    tasks = {}
    if isinstance(plan, dict):
        for task in [plan["direct_task"], *plan["subtasks"]]:
            tasks[task["subtask_id"]] = task
    allocations = (decision or {}).get("assignments", [])
    steps = []
    for selection in allocations:
        sid, mid = selection["subtask_id"], selection["model_id"]
        estimated = pred_map.get((sid, mid))
        actual = actual_map.get((sid, mid))
        task = tasks.get(sid, {})
        steps.append(dict(
            subtask_id=sid, model_id=mid, instruction=task.get("instruction"),
            dimensions=task.get("dimensions", []),
            depends_on=task.get("depends_on", []),
            input_tokens_est=estimated["input_tokens_est"] if estimated else None,
            output_tokens_est=estimated["output_tokens_est"] if estimated else None,
            actual_input_tokens=actual.get("actual_input_tokens") if actual else None,
            actual_output_tokens=actual.get("actual_output_tokens") if actual else None,
            actual_cost_usd=actual.get("actual_cost_usd") if actual else None,
            usage_source=actual.get("usage_source", "unavailable") if actual else "unavailable",
            execution_status=actual.get("status", "not_executed") if actual else "not_executed",
        ))
    return dict(
        execution_view_version="1.0", request_id=request_id,
        mode="real_execution", status=result.get("status"),
        source=dict(planner=service.pipeline_source or "unspecified",
                    predictor=(prediction or {}).get("predictor_version")),
        selected_plan=result.get("selected_plan"),
        steps=steps,
        estimated_total_cost_usd=(decision or {}).get("estimated_total_cost_usd"),
        actual_total_cost_usd=result.get("actual_total_cost_usd"),
        actual_usage_complete=bool(steps) and all(
            s["usage_source"] == "provider" for s in steps),
        # No raw model outputs: the requesting caller already has its RunResult.
    )
