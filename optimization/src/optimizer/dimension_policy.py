"""One source of truth for routing-only capability dimensions.

instruction_following is a measured/visible classifier label, but it is not
used as a hard historical quality filter or bottleneck-quality objective.
All eight labels remain untouched in the public TaskPlan V1.0 contract.
"""
NONBLOCKING_QUALITY_DIMENSIONS = frozenset({"instruction_following"})

def quality_dimensions(task):
    """Labels eligible for model quality gating (does not change TaskPlan)."""
    return [d for d in task["dimensions"] if d not in NONBLOCKING_QUALITY_DIMENSIONS]
