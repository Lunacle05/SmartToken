"""Typed optimization boundary; no optimization decisions are fabricated."""
from typing import Protocol


class OptimizationAlgorithm(Protocol):
    def optimize(self, *, run_request: dict, task_plan: dict,
                 prediction_matrix: dict, candidate_matrix: dict) -> dict:
        """Return an OptimizationDecision using verified predictions and candidates."""
        ...


def build_optimization_input(prediction_result: dict, candidate_matrix: dict) -> dict:
    """Reject partial or review-required results before algorithm consumption."""
    if not isinstance(prediction_result, dict) or not prediction_result.get("ready_for_optimization"):
        raise ValueError("prediction is incomplete or requires review/context")
    if prediction_result.get("status") != "ok" or prediction_result.get("pending_predictions"):
        raise ValueError("only complete predictions may enter optimization")
    if not isinstance(candidate_matrix, dict):
        raise ValueError("supply CandidateMatrix")
    request_id = prediction_result["request_id"]
    if candidate_matrix.get("request_id") != request_id:
        raise ValueError("candidate_matrix request_id must match prediction request_id")
    matrix = prediction_result["prediction_matrix"]
    if matrix.get("request_id") != request_id:
        raise ValueError("prediction_matrix request_id mismatch")
    model_ids = {row["model_id"] for row in matrix["predictions"]}
    if "eligible_models" in candidate_matrix:
        eligible = candidate_matrix["eligible_models"]
        if not isinstance(eligible, dict) or not eligible or any(not isinstance(mids, list) for mids in eligible.values()):
            raise ValueError("invalid eligible_models")
        selected = [mid for mids in eligible.values() for mid in mids]
    else:
        rows = candidate_matrix.get("candidates")
        if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
            raise ValueError("supply candidate model rows")
        selected = [row.get("model_id") for row in rows]
    if any(mid not in model_ids for mid in selected):
        raise ValueError("candidates must use trained model IDs; no fuzzy matching")
    return {"run_request": prediction_result["run_request"], "task_plan": prediction_result["task_plan"],
            "prediction_matrix": matrix, "candidate_matrix": candidate_matrix}
