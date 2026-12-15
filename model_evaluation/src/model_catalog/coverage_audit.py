"""8-dimension *evidence coverage* audit for the seven planning candidates.

Never promotes vendor scores or independent leaderboard means to the historic
YJR threshold scale. Every model × dimension has a row, even when no numeric
measurement exists. Missing is not zero. Offline, deterministic and read-only.
"""
from __future__ import annotations

import csv
from io import StringIO
import json
from pathlib import Path

DIMENSIONS = (
    'agents', 'coding', 'reasoning', 'knowledge', 'math',
    'multilingual', 'multimodal', 'instruction_following',
)


def audit_coverage(models):
    if not models:
        raise ValueError('Coverage audit requires a nonempty model catalog')
    rows, seen = [], set()
    for model in models:
        mid = model['model_id']
        if mid in seen:
            raise ValueError('Duplicate model ID in coverage audit')
        seen.add(mid)
        historic = model.get('quality_scores') or {}
        provider = model.get('official_dimension_evidence') or {}
        independent = model.get('independent_dimension_evidence') or {}
        for dim in DIMENSIONS:
            original = provider.get(dim) or {}
            metrics = original.get('benchmarks') or []
            verified_historical = (model.get('quality_evidence_verified') is True
                                   and historic.get(dim) is not None)
            raw_provider = bool(metrics)
            score = independent.get(dim)
            same_protocol = type(score) in (float, int)
            epoch_metrics = (model.get('epoch_ai_dimension_evidence') or {}).get(dim) or []
            if model.get('epoch_ai_match_status') != 'exact_release_family_and_version':
                epoch_metrics = []
            quantitative = verified_historical or raw_provider or same_protocol or bool(epoch_metrics)
            official_status = original.get('status', 'no_provider_evidence')
            unsupported = official_status == 'officially_unsupported_capability'
            if unsupported and quantitative:
                raise ValueError(f'Conflicting unsupported/quantitative evidence: {mid}/{dim}')
            tier = ('independent_and_provider' if same_protocol and raw_provider else
                    'independent_same_protocol' if same_protocol else
                    'provider_native_metric' if raw_provider else
                    'historic_verified_only' if verified_historical else
                    'independent_epoch_native_metric' if epoch_metrics else
                    'unsupported' if unsupported else
                    'documented_not_quantified' if official_status == 'documented_capability_without_comparable_score' else
                    'no_exact_version_measurement')
            source_links = sorted(set(
                [m['source_url'] for m in metrics if isinstance(m, dict) and m.get('source_url')]
                + ([model['independent_source_url']] if same_protocol and model.get('independent_source_url') else [])
                + ([model['epoch_ai_source_url']] if epoch_metrics and model.get('epoch_ai_source_url') else [])
                + ([original['claim_source_url']] if original.get('claim_source_url') else [])
            ))
            rows.append({
                'model_id': mid,
                'dimension': dim,
                'numeric_evidence_available': quantitative,
                'historic_yjr_score': historic.get(dim) if verified_historical else None,
                'historic_yjr_source_verified': verified_historical,
                'same_protocol_independent_score': float(score) if same_protocol else None,
                'independent_protocol': model.get('independent_evidence_protocol') if same_protocol else None,
                'provider_native_metric_count': len(metrics),
                'epoch_source_native_metric_count': len(epoch_metrics),
                'epoch_source_native_metrics': [f"{m['benchmark']} ({m['value']} {m['unit']})" for m in epoch_metrics],
                'epoch_evidence_source_url': model.get('epoch_ai_source_url') if epoch_metrics else None,
                'epoch_score_is_comparable_to_livebench_or_yjr': False,
                'provider_metric_labels': [f"{m['benchmark']} ({m['value']} {m['unit']})" for m in metrics],
                'provider_status': official_status,
                'source_urls': source_links,
                'coverage_tier': tier,
                'is_absent_score_zero': False,
                'cross_protocol_scores_are_comparable': False,
                'historical_score_source_valid': verified_historical,
                'historical_quality_threshold_met': (historic[dim] >= model.get('minimum_quality', {}).get(dim, 101)) if verified_historical else None,
                'research_measurement_is_not_a_quality_certificate': True,
            })
    by_dimension = {dim: {
        'any_numeric': sum(r['numeric_evidence_available'] for r in rows if r['dimension'] == dim),
        'independent_same_protocol': sum(r['same_protocol_independent_score'] is not None for r in rows if r['dimension'] == dim),
        'historic_verified': sum(r['historic_yjr_source_verified'] for r in rows if r['dimension'] == dim),
        'provider_native': sum(r['provider_native_metric_count'] > 0 for r in rows if r['dimension'] == dim),
        'epoch_native': sum(r['epoch_source_native_metric_count'] > 0 for r in rows if r['dimension'] == dim),
    } for dim in DIMENSIONS}
    unsupported_count = sum(r['coverage_tier'] == 'unsupported' for r in rows)
    summary = {
        'models': len(models), 'dimensions': len(DIMENSIONS), 'total_slots': len(rows),
        'numeric_evidence_any_source': sum(r['numeric_evidence_available'] for r in rows),
        'same_protocol_independent_scores': sum(r['same_protocol_independent_score'] is not None for r in rows),
        'provider_native_quantified': sum(r['provider_native_metric_count'] > 0 for r in rows),
        'epoch_source_native_quantified': sum(r['epoch_source_native_metric_count'] > 0 for r in rows),
        'epoch_nonoverlapping_newly_covered': sum(r['coverage_tier'] == 'independent_epoch_native_metric' for r in rows),
        'model_identity_review_required': [m['model_id'] for m in models if m.get('epoch_ai_match_status') == 'catalog_alias_release_date_conflict'],
        'historic_source_verified_scores': sum(r['historic_yjr_source_verified'] for r in rows),
        'not_yet_quantified_slots': sum(not r['numeric_evidence_available'] for r in rows),
        'officially_unsupported_slots': unsupported_count,
        'unquantified_non_unsupported_slots': sum(not r['numeric_evidence_available'] and r['coverage_tier'] != 'unsupported' for r in rows),
        'all_eight_dimensions_with_historic_quality_scores': all(r['historical_score_source_valid'] for r in rows),
        'by_dimension': by_dimension,
        'interpretation': ('Numeric evidence across native protocols is NOT 0–100 comparable model quality. '
                           'Only the separate YJR historical score is admissible for the current hard quality gate.'),
    }
    return {'schema_version': '1.0', 'summary': summary, 'rows': rows}


def csv_text(report):
    fieldnames = ('model_id', 'dimension', 'coverage_tier', 'numeric_evidence_available',
                  'historic_yjr_score', 'same_protocol_independent_score', 'independent_protocol',
                  'provider_status', 'provider_native_metric_count', 'provider_metric_labels',
                  'epoch_source_native_metric_count','epoch_source_native_metrics',
                  'source_urls', 'historical_score_source_valid', 'historical_quality_threshold_met')
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in report['rows']:
        writer.writerow({key: (' | '.join(row[key]) if isinstance(row[key], list) else row[key]) for key in fieldnames})
    return output.getvalue()


def export_coverage(models, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    report = audit_coverage(models)
    (out / 'YJR_7x8_evidence_coverage.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (out / 'YJR_7x8_evidence_coverage.csv').write_text('\ufeff' + csv_text(report), encoding='utf-8')
    return report
