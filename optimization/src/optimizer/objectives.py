"""Comparable quality proxies and exact ordering; no fabricated success probabilities."""
from decimal import Decimal
from fractions import Fraction
from math import isfinite
from optimization.src.optimizer.dimension_policy import quality_dimensions


def task_quality(task, model, policy):
    if not policy.quality_mode or model.get('quality_source') != policy.quality_source:
        return None
    values = [model['quality_scores'].get(d) for d in quality_dimensions(task)]
    if not values or any(v is None or not 0 <= v <= 1 for v in values):
        return None
    return min(Decimal(str(v)) for v in values)


def objective_prefix(cost, quality, priority):
    if quality is None:
        return (cost,)
    if priority == 'cost_first':
        return cost, -quality
    if priority == 'quality_first':
        return -quality, cost
    if cost == 0:
        # Positive quality at zero incremental cost dominates paid ratios;
        # choose its highest quality. 0/0 has no defined efficiency.
        return (0, -quality, cost) if quality > 0 else None
    return 1, -(Fraction(quality) / Fraction(cost)), cost, -quality


def allocation_key(allocation, best):
    prefix = best.get('rank_key', best['key'])[:-1]
    return (*prefix, allocation['plan_type'] != 'direct', best['key'][1])


def efficiency(cost, quality):
    if quality is None:
        return None, 'quality_unavailable'
    if cost == 0:
        return None, 'zero_cost_positive_quality' if quality > 0 else 'undefined_zero_cost_zero_quality'
    value = float(quality / cost)
    return (value, 'finite') if isfinite(value) else (None, 'finite_out_of_float_range')
