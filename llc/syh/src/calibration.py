"""Validation-only corrections and empirical historical forecast bands.

The underlying checkpoint was selected on validation. The order statistic used
here does not turn reused validation data or a new request into a conformal
coverage guarantee. No labels from project test rows enter this module's fit.
"""
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal, ROUND_CEILING
import hashlib
import json
import math
from statistics import median


SCHEMA_VERSION = 'historical-calibration-v1'
TEMPLATE_VERSION = 'recommendation-text-v1'
MINIMUM_GROUPS = 20
LIMITATIONS = [
    'The DL checkpoint was already selected using project validation; these are '
    'empirical historical bands, not independent conformal coverage guarantees.',
    'New requests have unknown generation conditions and possible distribution '
    'shift; nominal coverage is a historical reference, not guaranteed coverage.',
    'Corrections are restricted to matched no-labels Direct forecasts without '
    'materials or dependencies and within the observed validation character range.',
    'Output forecasts are never clipped to a requested generation cap.',
]


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def _finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def _valid_fingerprint(value):
    return (isinstance(value, dict) and value.get('predictor_variant') == 'no_labels'
            and all(isinstance(value.get(key), str) and len(value[key]) == 64
                    and all(c in '0123456789abcdef' for c in value[key])
                    for key in ('checkpoint_sha256', 'config_sha256')))


def finite_sample_rank(group_count, coverage):
    """One-based ceil((n+1)*coverage); refuse an unbounded order statistic."""
    if type(group_count) is not int or group_count < 1:
        raise ValueError('Positive calibration groups required')
    if type(coverage) not in (int, float) or not math.isfinite(coverage) or not 0 < coverage < 1:
        raise ValueError('coverage must lie strictly between zero and one')
    rank = int((Decimal(group_count + 1) * Decimal(str(coverage))).to_integral_value(rounding=ROUND_CEILING))
    if rank > group_count:
        raise ValueError('Insufficient calibration groups for a finite residual band')
    return rank


def fit_calibration(rows, *, provenance, coverage=.9):
    """Fit only project-valid rows after rejecting cross-split question leakage.

    ``group_id`` must identify the normalized original question, never a model
    response, prompt variant, or row. A question's records all share a partition.
    Each correction-fit question contributes its median signed residual. Each
    interval-calibration question contributes its maximum absolute residual, so
    repeated generations do not masquerade as independent calibration groups.
    Train/test outcomes are deliberately neither validated nor read by the fit.
    """
    if (not isinstance(provenance, dict)
            or not _valid_fingerprint(provenance.get('predictor_fingerprint'))
            or provenance.get('template_version') != TEMPLATE_VERSION):
        raise ValueError('Exact no-labels predictor hashes and template provenance required')
    finite_sample_rank(10**9, coverage)
    groups = defaultdict(set)
    valid = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('group_id'), str) or not row['group_id'].strip():
            raise ValueError('Every row requires an original-question group_id')
        if row.get('split') not in ('train', 'valid', 'test'):
            raise ValueError('Unknown project split')
        groups[row['group_id']].add(row['split'])
        if row['split'] != 'valid':
            continue
        if not isinstance(row.get('model_id'), str) or not row['model_id'].strip():
            raise ValueError('Validation row requires a model_id')
        if not all(_finite_nonnegative(row.get(k)) for k in ('predicted_tokens', 'actual_tokens')):
            raise ValueError('Validation token observations must be finite and nonnegative')
        if type(row.get('input_chars')) is not int or row['input_chars'] < 1:
            raise ValueError('Validation input_chars must be a positive integer')
        valid.append({k: row[k] for k in ('group_id', 'split', 'model_id', 'predicted_tokens',
                                         'actual_tokens', 'input_chars')})
    if any(len(splits) != 1 for splits in groups.values()):
        raise ValueError('Original question leakage across project splits')
    if not valid:
        raise ValueError('No project validation rows supplied')
    # Exact duplicates must not gain statistical weight or alter the row hash.
    valid = sorted({json.dumps(row, sort_keys=True, separators=(',', ':')): row
                    for row in valid}.values(), key=lambda row: (row['group_id'], row['model_id'],
                    row['predicted_tokens'], row['actual_tokens'], row['input_chars']))
    ordered = sorted({r['group_id'] for r in valid},
                     key=lambda group: (hashlib.sha256(('calibration-v1:' + group).encode()).hexdigest(), group))
    fit_groups, calibration_groups = set(ordered[::2]), set(ordered[1::2])
    by_model = defaultdict(list)
    for row in valid:
        by_model[row['model_id']].append(row)
    models = {}
    for mid, records in sorted(by_model.items()):
        fit_residuals = defaultdict(list)
        calibration_records = defaultdict(list)
        for row in records:
            if row['group_id'] in fit_groups:
                fit_residuals[row['group_id']].append(row['actual_tokens'] - row['predicted_tokens'])
            else:
                calibration_records[row['group_id']].append(row)
        model = dict(status='insufficient_groups', correction_tokens=None, radius_tokens=None,
                     fit_groups=len(fit_residuals), calibration_groups=len(calibration_records),
                     fit_records=sum(map(len, fit_residuals.values())),
                     calibration_records=sum(map(len, calibration_records.values())),
                     input_chars_min=min(r['input_chars'] for r in records),
                     input_chars_max=max(r['input_chars'] for r in records), residual_rank=None)
        models[mid] = model
        if min(len(fit_residuals), len(calibration_records)) < MINIMUM_GROUPS:
            continue
        try:
            rank = finite_sample_rank(len(calibration_records), coverage)
        except ValueError:
            continue
        correction = median(median(values) for values in fit_residuals.values())
        residuals = sorted(max(abs(row['actual_tokens'] - max(0, round(row['predicted_tokens'] + correction)))
                               for row in records) for records in calibration_records.values())
        model.update(status='ready', correction_tokens=correction,
                     radius_tokens=math.ceil(residuals[rank - 1]), residual_rank=rank)
    return dict(schema_version=SCHEMA_VERSION, provenance=deepcopy(provenance), coverage=coverage,
                method='per_model_group_median_bias_then_group_max_absolute_residual',
                minimum_groups_per_partition=MINIMUM_GROUPS, models=models,
                partition=dict(method='sha256_sorted_original_groups_alternating_v1',
                               correction_group_ids=sorted(fit_groups),
                               calibration_group_ids=sorted(calibration_groups),
                               correction_groups_sha256=_digest(sorted(fit_groups)),
                               calibration_groups_sha256=_digest(sorted(calibration_groups)),
                               validation_rows_sha256=_digest(valid)),
                checkpoint_selected_on_validation=True, guaranteed_coverage=False,
                limitations=list(LIMITATIONS))


def calibrate_prediction(artifact, *, model_id, raw_prediction, input_chars, scope):
    """Apply a matched historical correction, otherwise return raw with a reason."""
    result = dict(raw_prediction=raw_prediction, corrected_prediction=raw_prediction,
                  applied=False, reason=None, interval=None, provenance=None,
                  limitations=list(LIMITATIONS))

    def reject(reason):
        result['reason'] = reason
        return result

    if not _finite_nonnegative(raw_prediction):
        return reject('invalid_raw_prediction')
    if not isinstance(artifact, dict) or artifact.get('schema_version') != SCHEMA_VERSION:
        return reject('invalid_artifact')
    provenance = artifact.get('provenance')
    if (not isinstance(provenance, dict) or not _valid_fingerprint(provenance.get('predictor_fingerprint'))
            or provenance.get('template_version') != TEMPLATE_VERSION):
        return reject('invalid_artifact')
    result['provenance'] = deepcopy(provenance)
    required_scope = ('predictor_fingerprint', 'template_version', 'task_type',
                      'has_materials', 'has_dependencies')
    if not isinstance(scope, dict) or any(key not in scope for key in required_scope):
        return reject('scope_mismatch')
    if type(scope['has_materials']) is not bool or type(scope['has_dependencies']) is not bool:
        return reject('scope_mismatch')
    if scope['has_materials']:
        return reject('materials_present')
    if scope['has_dependencies']:
        return reject('dependencies_present')
    if scope['task_type'] != 'direct':
        return reject('unsupported_task_type')
    if scope['template_version'] != provenance['template_version']:
        return reject('template_mismatch')
    if scope['predictor_fingerprint'] != provenance['predictor_fingerprint']:
        return reject('predictor_mismatch')
    if not isinstance(artifact.get('models'), dict):
        return reject('invalid_artifact')
    if not isinstance(model_id, str) or model_id not in artifact['models']:
        return reject('unknown_model')
    model = artifact['models'][model_id]
    if not isinstance(model, dict):
        return reject('invalid_artifact')
    if model.get('status') != 'ready':
        return reject('insufficient_groups')
    if type(input_chars) is not int or input_chars < 1:
        return reject('invalid_input_chars')
    low, high = model.get('input_chars_min'), model.get('input_chars_max')
    correction, radius, coverage = model.get('correction_tokens'), model.get('radius_tokens'), artifact.get('coverage')
    if (type(low) is not int or type(high) is not int or not 1 <= low <= high
            or type(correction) not in (int, float) or not math.isfinite(correction)
            or not _finite_nonnegative(radius) or type(coverage) not in (int, float)
            or not math.isfinite(coverage) or not 0 < coverage < 1):
        return reject('invalid_artifact')
    if any(type(model.get(key)) is not int or model[key] < MINIMUM_GROUPS
           for key in ('fit_groups', 'calibration_groups')):
        return reject('invalid_artifact')
    try:
        expected_rank = finite_sample_rank(model['calibration_groups'], coverage)
    except ValueError:
        return reject('invalid_artifact')
    if type(model.get('residual_rank')) is not int or model['residual_rank'] != expected_rank:
        return reject('invalid_artifact')
    if not low <= input_chars <= high:
        return reject('input_out_of_range')
    corrected = max(0, round(raw_prediction + correction))
    result.update(corrected_prediction=corrected, applied=True, reason='historical_reference_applied',
                  interval=dict(lower=max(0, math.floor(corrected - radius)),
                                upper=math.ceil(corrected + radius), nominal_coverage=coverage,
                                kind='historical_reference', guaranteed_coverage=False))
    return result
