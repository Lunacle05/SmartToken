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
    if not isinstance(candidate_matrix, dict) or not isinstance(candidate_matrix.get("candidates"), list) or not candidate_matrix["candidates"]:
        raise ValueError("supply real candidate_matrix.candidates with model capabilities and prices")
    request_id = prediction_result["request_id"]
    if candidate_matrix.get("request_id") != request_id:
        raise ValueError("candidate_matrix request_id must match prediction request_id")
    matrix = prediction_result["prediction_matrix"]
    if matrix.get("request_id") != request_id:
        raise ValueError("prediction_matrix request_id mismatch")
    model_ids = {row["model_id"] for row in matrix["predictions"]}
    if any(not isinstance(row, dict) or row.get("model_id") not in model_ids for row in candidate_matrix["candidates"]):
        raise ValueError("candidates must use trained model IDs; no fuzzy matching")
    return {"run_request": prediction_result["run_request"], "task_plan": prediction_result["task_plan"],
            "prediction_matrix": matrix, "candidate_matrix": candidate_matrix}
