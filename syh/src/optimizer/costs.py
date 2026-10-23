"""Internal settings only; no additions to frozen upstream JSON."""
from dataclasses import dataclass, field
from decimal import Decimal


def usd(input_tokens, output_tokens, model):
    p = model['pricing']
    return (Decimal(input_tokens) * Decimal(str(p['input_usd_per_1m'])) +
            Decimal(output_tokens) * Decimal(str(p['output_usd_per_1m']))) / Decimal(1000000)


@dataclass(frozen=True)
class ExtraCall:
    model_id: str
    input_tokens: int
    output_tokens: int


@dataclass
class CostPolicy:
    # None: no planner/merge call, not an unknown free call.
    planner: ExtraCall | None = None
    merge: ExtraCall | None = None
    max_retries: int = 0
    # LLC must confirm whether downstream input estimates already include context.
    input_includes_context: bool = True
    # Demo only: production quality policy is provided by YJR.
    allow_unknown_quality: bool = False
    minimum_quality: dict = field(default_factory=dict)


def estimate_workflow(tasks, assignment, predictions, models, policy, split=False):
    costs, context_cost = {}, Decimal(0)
    for task in tasks:
        sid, mid = task['subtask_id'], assignment[task['subtask_id']]
        p = predictions[sid, mid]
        extra_input = 0
        if not policy.input_includes_context:
            extra_input = sum(predictions[ref[:-7], assignment[ref[:-7]]]['output_tokens_est']
                              for ref in task['input_refs'] if ref.endswith('.output'))
        context_cost += usd(extra_input, 0, models[mid])
        costs[sid] = usd(p['input_tokens_est'], p['output_tokens_est'], models[mid])
    overhead = context_cost
    for extra in (policy.planner, policy.merge if split else None):
        if extra:
            overhead += usd(extra.input_tokens, extra.output_tokens, models[extra.model_id])
    # Conservative reserve for every allowed workflow retry, including merge.
    retry_base = sum(costs.values(), Decimal(0)) + context_cost
    if split and policy.merge:
        retry_base += usd(policy.merge.input_tokens, policy.merge.output_tokens, models[policy.merge.model_id])
    overhead += retry_base * policy.max_retries
    return costs, overhead, sum(costs.values(), overhead)
