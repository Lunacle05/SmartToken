"""Compatibility entry point using the existing frozen SYH optimizer."""
import json
import os
from pathlib import Path
import sys

project = Path(__file__).resolve().parents[1]
if not (project/'syh').is_dir():
    project = project.parent
if str(project) not in sys.path:
    sys.path.insert(0, str(project))

from syh.src.optimizer.costs import CostPolicy
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.plan_selector import choose_execution_plan


def optimize(*, run_request: dict, task_plan: dict, prediction_matrix: dict, candidate_matrix: dict) -> dict:
    path = os.environ.get('SMARTTOKEN_MODELS_PATH')
    if not path:
        raise ValueError('Set SMARTTOKEN_MODELS_PATH to the reviewed bare Catalog JSON')
    if 'eligible_models' not in candidate_matrix:
        raise ValueError('Normalize candidates to frozen CandidateMatrix using the SYH handoff adapter')
    if any('input_tokens_est' not in row for row in prediction_matrix['predictions']):
        raise ValueError('Complete input token counts are required')
    models = json.loads(Path(path).read_text(encoding='utf-8'))
    quality_path = os.environ.get('SMARTTOKEN_QUALITY_POLICY_PATH')
    quality = json.loads(Path(quality_path).read_text(encoding='utf-8')) if quality_path else {}
    unknown = os.environ.get('SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY', '0')
    context = os.environ.get('SMARTTOKEN_INPUT_INCLUDES_CONTEXT', '1')
    if unknown not in ('0', '1') or context not in ('0', '1'):
        raise ValueError('Quality/context flags must be 0 or 1')
    policy = CostPolicy(
        minimum_quality=quality.get('minimum_quality', {}),
        quality_mode=quality.get('quality_mode'),quality_source=quality.get('quality_source'),
        allow_unknown_quality=unknown == '1', input_includes_context=context == '1')
    allocations = assign_models(task_plan, candidate_matrix, prediction_matrix,
                                run_request['constraints'], models, request=run_request, policy=policy)
    return choose_execution_plan(run_request, allocations)
