"""Internal settings only; no additions to frozen upstream JSON."""
from dataclasses import dataclass, field
from decimal import Decimal
from syh.src.contracts import DIMENSIONS, number, require, tokens


def usd(input_tokens, output_tokens, model):
    p = model['pricing']
    amount = (Decimal(input_tokens) * Decimal(str(p['input_usd_per_1m'])) +
              Decimal(output_tokens) * Decimal(str(p['output_usd_per_1m']))) / Decimal(1000000)
    require(number(float(amount)), 'Cost cannot be represented as finite USD')
    return amount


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
    # Explicit opt-in for a single comparable historical success-fraction cohort.
    quality_mode: str | None = None
    quality_source: str | None = None
    # Ranking resource only. USD budget validation remains independent.
    objective: str = 'usd'


def validate_policy(policy, models):
    """Internal configuration validation; does not extend upstream JSON."""
    require(isinstance(policy, CostPolicy), 'invalid cost policy')
    require(policy.objective in ('usd', 'total_tokens'), 'invalid optimization objective')
    require(tokens(policy.max_retries), 'invalid retry policy')
    require(type(policy.input_includes_context) is bool and type(policy.allow_unknown_quality) is bool, 'policy flags must be bool')
    require(isinstance(policy.minimum_quality, dict) and set(policy.minimum_quality) <= DIMENSIONS and
            all(number(x) for x in policy.minimum_quality.values()), 'invalid quality thresholds')
    require(policy.quality_mode in (None, 'bottleneck_0_1'), 'invalid quality objective')
    if policy.quality_mode:
        require(isinstance(policy.quality_source, str) and bool(policy.quality_source.strip()), 'missing comparable quality source')
        require(all(x <= 1 for x in policy.minimum_quality.values()), 'success-fraction thresholds must be 0..1')
    catalog = {m['model_id']: m for m in models}
    for extra in (policy.planner, policy.merge):
        if extra is not None:
            require(isinstance(extra, ExtraCall), 'invalid overhead configuration')
            require(isinstance(extra.model_id, str) and extra.model_id in catalog, 'invalid overhead model')
            require(tokens(extra.input_tokens) and tokens(extra.output_tokens), 'invalid overhead tokens')
            usd(extra.input_tokens, extra.output_tokens, catalog[extra.model_id])


def overhead_feasible(extra, models):
    if extra is None:
        return True
    model = models[extra.model_id]
    return (model['callable'] and 'text' in model['input_modalities'] and
            extra.input_tokens + extra.output_tokens <= model['context_window_tokens'])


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


def estimate_workflow_tokens(tasks, assignment, predictions, policy, split=False):
    """Model-specific counts; retry reserve is not observed or expected usage."""
    base_input = output = context_input = 0
    for task in tasks:
        sid = task['subtask_id']
        pred = predictions[sid, assignment[sid]]
        base_input += pred['input_tokens_est']
        output += pred['output_tokens_est']
        if not policy.input_includes_context:
            context_input += sum(predictions[ref[:-7], assignment[ref[:-7]]]['output_tokens_est']
                                 for ref in task['input_refs'] if ref.endswith('.output'))
    planner = policy.planner.input_tokens + policy.planner.output_tokens if policy.planner else 0
    merge = policy.merge.input_tokens + policy.merge.output_tokens if split and policy.merge else 0
    retry = (base_input + output + context_input + merge) * policy.max_retries
    return dict(base_input=base_input, output=output, context_input=context_input,
                planner=planner, merge=merge, retry_reserve=retry,
                total=base_input + output + context_input + planner + merge + retry)
