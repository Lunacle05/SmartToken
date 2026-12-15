"""Apply the same transparent selection semantics to preview and execution."""
from optimization.src.optimizer.objectives import allocation_key
from optimization.src.planning_policy import use_explicit_split


def structural_preference(request, task_plan=None):
    """Explicit multi-stage tasks: balanced/quality may favor feasible Split.

    Only applies when objective quality is *unavailable*. Cost-first retains
    the real minimum-cost route. No fictitious quality scores are created.
    """
    return (task_plan is not None and use_explicit_split(request, task_plan)
            and request['constraints']['quality_priority'] in ('balanced', 'quality_first'))


def selection_key(request, allocation, best, task_plan=None):
    if structural_preference(request, task_plan) and best.get('quality') is None:
        return (allocation['plan_type'] != 'split', *allocation_key(allocation, best))
    return (False, *allocation_key(allocation, best))
