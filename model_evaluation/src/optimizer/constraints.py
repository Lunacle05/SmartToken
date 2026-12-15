"""SYH-compatible conservative quality callback, not a solver."""
from optimization.src.contracts import DIMENSIONS, number, require
from optimization.src.optimizer.solver import required_capabilities
from optimization.src.optimizer.dimension_policy import quality_dimensions


def is_feasible(subtask, model, constraints):
    ok, reason = required_capabilities(subtask, model)
    if not ok:
        return ok, reason
    minimum = constraints.get('minimum_quality', {})
    allow = constraints.get('allow_unknown_quality', False)
    require(type(allow) is bool and isinstance(minimum, dict) and set(minimum) <= DIMENSIONS
            and all(number(v) for v in minimum.values()), 'invalid quality policy')
    unknown = False
    for dim in quality_dimensions(subtask):
        score, threshold = model['quality_scores'].get(dim), minimum.get(dim)
        if score is None or not model.get('quality_source') or threshold is None:
            unknown = True
        elif score < threshold:
            return False, 'QUALITY_RULE_FAILED'
    if unknown and not allow:
        return False, 'QUALITY_UNKNOWN'
    # Full workflow budget and model-specific predicted context are checked by SYH.
    return True, 'eligible; quality unknown (explicit policy)' if unknown else 'eligible; historical quality rule passed'
