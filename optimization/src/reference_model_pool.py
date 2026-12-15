"""Read-only YJR reference catalog with quality-evidence provenance.

No model here is executable. Preserving incomplete quality evidence allows the
UI to report why a priced model is NOT yet a qualified routing option.
"""
import hashlib
import json
import math
from decimal import Decimal
from copy import deepcopy
from pathlib import Path
from model_evaluation.src.model_catalog.official_evidence import load_official_eight_dimension_evidence
from model_evaluation.src.model_catalog.independent_evidence import load_independent_eight_dimension_evidence
from model_evaluation.src.model_catalog.epoch_ai_scorecard import load_epoch_ai_scorecard


def _quality_policy(path):
    policy_path = path.with_name('quality_policy.json')
    if not policy_path.is_file():
        return {}, False, 'QUALITY_POLICY_MISSING', {}
    policy = json.loads(policy_path.read_text(encoding='utf-8-sig'))
    if not isinstance(policy, dict) or not isinstance(policy.get('minimum_quality'), dict):
        raise ValueError('Invalid YJR quality policy')
    thresholds = policy['minimum_quality']
    for dim, threshold in thresholds.items():
        if not isinstance(dim, str) or type(threshold) not in (int,float) or not math.isfinite(threshold) or not 0 <= threshold <= 100:
            raise ValueError('Invalid quality dimension threshold')
    evidence = path.parent.parent / 'data' / 'catalog' / 'lmspeed.snapshot.json'
    expected = policy.get('evidence_snapshot_sha256')
    if not isinstance(expected,str) or len(expected)!=64 or not evidence.is_file():
        return policy, False, 'QUALITY_SNAPSHOT_UNAVAILABLE', {}
    raw_bytes = evidence.read_bytes()
    actual = hashlib.sha256(raw_bytes).hexdigest()
    snapshot_reason = 'QUALITY_SNAPSHOT_VERIFIED'
    if expected != actual:
        # Git checkout/ZIP extraction may convert CRLF to LF. Accept ONLY a
        # byte-for-byte reconstruction of the recorded SHA256, not an updated
        # hash or a semantic 'looks alike' comparison. All other edits fail.
        if b'\r' in raw_bytes:
            return policy, False, 'QUALITY_SNAPSHOT_HASH_MISMATCH', {}
        rebuilt = raw_bytes.replace(b'\n', b'\r\n')
        if rebuilt == raw_bytes or hashlib.sha256(rebuilt).hexdigest() != expected:
            return policy, False, 'QUALITY_SNAPSHOT_HASH_MISMATCH', {}
        snapshot_reason = 'QUALITY_SNAPSHOT_VERIFIED_CRLF_RECONSTRUCTED'
    try:
        snapshot_rows=json.loads(evidence.read_text(encoding='utf-8-sig'))
        snapshot_map={row['dimension']:row for row in snapshot_rows}
    except (ValueError,TypeError,KeyError):
        return policy, False, 'QUALITY_SNAPSHOT_INVALID', {}
    return policy, True, snapshot_reason, snapshot_map


def _quality_record_matches(model, source_row, snapshot_map):
    if not isinstance(source_row,dict) or not isinstance(source_row.get('dimensions'),dict):
        return False
    slug=source_row.get('benchmark_slug')
    for dim,score in model['quality_scores'].items():
        evidence=source_row['dimensions'].get(dim)
        snapshot=snapshot_map.get(dim)
        if not isinstance(evidence,dict) or not isinstance(snapshot,dict):return False
        observed=snapshot.get('records',{}).get(slug)
        if evidence.get('observation')!=observed or evidence.get('decision_score')!=score:
            return False
        expected=None
        if isinstance(observed,dict) and observed.get('rating')=='正式评级' and observed.get('score') is not None and observed.get('uncertainty_80') is not None:
            try:
                expected=float(max(Decimal(0),Decimal(str(observed['score']))-Decimal(str(observed['uncertainty_80']))))
            except Exception:
                return False
        if score!=expected:return False
    return True


def load_reference_model_pool(filename):
    if not filename:
        return []
    path = Path(filename).expanduser().resolve(strict=True)
    if path.stat().st_size > 2_000_000:
        raise ValueError('Reference model pool file is too large')
    raw = json.loads(path.read_text(encoding='utf-8-sig'))
    sources_path = path.with_name('model_sources.json')
    sources = json.loads(sources_path.read_text(encoding='utf-8-sig')) if sources_path.is_file() else {}
    if not isinstance(sources,dict):
        raise ValueError('Invalid YJR model source ledger')
    quality_policy, snapshot_verified, snapshot_reason, snapshot_map = _quality_policy(path)
    thresholds = quality_policy.get('minimum_quality', {})
    expected_source = quality_policy.get('source_id')
    rows = raw if isinstance(raw,list) else raw.get('models') if isinstance(raw,dict) else None
    if not isinstance(rows,list):
        raise ValueError('Reference model pool needs a models array')
    official_rows = load_official_eight_dimension_evidence(
        path.parent.parent / 'data/catalog/official_eight_dimension_evidence.json',
        model_ids=[m['model_id'] for m in rows])
    research_rows = load_independent_eight_dimension_evidence(
        path.parent.parent / 'data/catalog/livebench_v1_2026_06_25.json',
        model_ids=[m['model_id'] for m in rows],
        pin_file=(path.parent / 'independent_evidence_policy.json')
        if (path.parent.parent / 'data/catalog/livebench_v1_2026_06_25.json').is_file() else None)
    supplemental_rows = load_epoch_ai_scorecard(
        path.parent.parent / 'data/catalog/epoch_ai_exact_version_2026_11_23.json',
        model_ids=[m['model_id'] for m in rows],
        pin_file=path.parent / 'epoch_ai_evidence_policy.json')
    output,seen=[],set()
    for item in rows:
        if not isinstance(item,dict):
            raise ValueError('Invalid reference model')
        model_id, prices = item.get('model_id'), item.get('pricing')
        if not isinstance(model_id,str) or not model_id or model_id in seen or not isinstance(prices,dict):
            raise ValueError('Invalid/duplicate reference model ID or missing pricing')
        inp,out=prices.get('input_usd_per_1m'),prices.get('output_usd_per_1m')
        if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in (inp,out)):
            raise ValueError(f'Invalid USD per 1M token prices for {model_id}')
        seen.add(model_id)
        modalities=item.get('input_modalities',['text'])
        if not isinstance(modalities,list) or not all(isinstance(x,str) for x in modalities):
            raise ValueError(f'Invalid reference modalities for {model_id}')
        window=item.get('context_window_tokens')
        if window is not None and (type(window) is not int or window<=0):
            raise ValueError(f'Invalid reference context window for {model_id}')
        tools=item.get('supports_tools',False)
        if type(tools) is not bool:
            raise ValueError(f'Invalid tool capability for {model_id}')
        scores=item.get('quality_scores') or {}
        if not isinstance(scores,dict):
            raise ValueError(f'Invalid quality scores for {model_id}')
        if any(not isinstance(k,str) or (v is not None and
                 (type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=100))
               for k,v in scores.items()):
            raise ValueError(f'Invalid quality values for {model_id}')
        source_entry=sources.get(model_id) or {}
        provenance=source_entry.get('pricing') or {} if isinstance(source_entry,dict) else {}
        if not isinstance(provenance,dict):
            provenance={}
        quality_source=item.get('quality_source')
        source_matches=(_quality_record_matches(item,source_entry,snapshot_map)
                        if snapshot_verified else False)
        integrity=snapshot_verified and bool(expected_source) and quality_source==expected_source and source_matches
        output.append(dict(model_id=model_id,provider=str(item.get('provider') or 'unknown'),
            input_usd_per_1m=float(inp),output_usd_per_1m=float(out),
            price_date=str(item.get('price_date') or 'unknown'),
            price_basis=str(provenance.get('basis') or 'historical_configured_rate'),
            price_exact_for_all_requests=provenance.get('exact_for_all_requests') is True,
            price_tiers=deepcopy(provenance.get('tiers') or []),
            input_modalities=modalities.copy(),context_window_tokens=window,supports_tools=tools,
            quality_scores=scores.copy(),minimum_quality=thresholds.copy(),
            quality_source=quality_source,quality_evidence_verified=integrity,
            quality_integrity_reason=(snapshot_reason if not snapshot_verified else
                ('QUALITY_EVIDENCE_UNMATCHED' if not integrity else snapshot_reason)),
            source='configured_yjr_reference',callable=False,
            official_dimension_evidence=deepcopy(official_rows.get(model_id, {}).get('dimensions', {})),
            official_provider_version=official_rows.get(model_id, {}).get('provider_model_version'),
            official_lifecycle=deepcopy(official_rows.get(model_id, {}).get('lifecycle')),
            official_raw_benchmarks_not_routing_scores=True,
            independent_dimension_evidence=deepcopy(research_rows.get(model_id, {}).get('dimensions', {})),
            independent_evidence_protocol=('LiveBench-v1-2026-06-25-category-mean' if model_id in research_rows else None),
            independent_evidence_status=research_rows.get(model_id, {}).get('evidence_status', 'unavailable'),
            independent_evaluated_label=research_rows.get(model_id, {}).get('evaluated_label'),
            independent_source_url=('https://livebench.ai/v1/' if model_id in research_rows else None),
            independent_only_observational=True,
            epoch_ai_dimension_evidence=deepcopy(supplemental_rows.get(model_id,{}).get('dimensions',{})),
            epoch_ai_evaluated_label=supplemental_rows.get(model_id,{}).get('evaluated_label'),
            epoch_ai_match_status=supplemental_rows.get(model_id,{}).get('match_status'),
            epoch_ai_source_url=supplemental_rows.get(model_id,{}).get('source_url'),
            epoch_ai_no_cross_protocol_quality_ranking=True))
        if len(output)>50:
            raise ValueError('Reference catalogue has too many models')
    return output
