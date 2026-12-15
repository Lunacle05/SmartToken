"""Build frozen V1.0 models from reviewed official facts and captured real scores.

No network, inference, synthetic models, invented scores or API credentials.
"""
import hashlib
import json
from pathlib import Path
from decimal import Decimal
from model_evaluation.src.task_decomposer.ml_baselines import LABELS
from optimization.src.contracts import validate_models

ROOT = Path(__file__).parent
AS_OF = '2026-11-05'
CLAUDE_DOC = 'https://platform.claude.com/docs/en/models/'
DEEPSEEK_DOC = 'https://api-docs.deepseek.com/quick_start/pricing/'

# Reviewed official first-party direct-API list prices, not reseller quotations.
# context is a conservative decimal interpretation of provider's advertised M/K.
FACTS = [
    ('claude-opus-5-5', 'anthropic', '5.5; API ID has no dated snapshot suffix', 'claude-opus-5-5',
     1000000, ['text', 'image'], 4.0, 20.0, 'active', CLAUDE_DOC+'opus-5-5/overview'),
    ('claude-sonnet-5-5', 'anthropic', '5.5; API ID has no dated snapshot suffix', 'claude-sonnet-5-5',
     1000000, ['text', 'image'], 2.0, 10.0, 'active', CLAUDE_DOC+'sonnet-5-5/overview'),
    ('claude-haiku-5-5', 'anthropic', '5.5; API ID has no dated snapshot suffix', 'claude-haiku-5-5',
     1000000, ['text', 'image'], 0.5, 2.5, 'active', CLAUDE_DOC+'haiku-5-5/overview'),
    ('claude-haiku-4-5-20251001', 'anthropic', '20251001', 'claude-haiku-4-5',
     200000, ['text', 'image'], 1.0, 5.0, 'active_legacy', CLAUDE_DOC+'haiku-4-5/overview'),
    ('claude-sonnet-4-5-20250929', 'anthropic', '20250929', 'claude-sonnet-4-5',
     200000, ['text', 'image'], 3.0, 15.0, 'deprecated', CLAUDE_DOC+'sonnet-4-5/overview'),
    ('deepseek-flash', 'deepseek', 'DeepSeek-V4.1-Flash-1017', 'deepseek-v4-1-flash-1017',
     1000000, ['text', 'image'], 0.30, 1.20, 'active', DEEPSEEK_DOC),
    ('deepseek-v4-pro', 'deepseek', 'DeepSeek-V4-Pro-0813', 'deepseek-v4-pro-0813',
     1000000, ['text'], 1.32, 3.96, 'active', DEEPSEEK_DOC),
]


def build():
    snapshot_path = ROOT / 'data/catalog/lmspeed.snapshot.json'
    snapshots = json.loads(snapshot_path.read_text(encoding='utf-8'))
    if {s['dimension'] for s in snapshots} != set(LABELS) or len(snapshots) != 8:
        raise ValueError('all eight source pages required')
    if any(s['retrieved_on'] != AS_OF for s in snapshots):
        raise ValueError('source retrieval dates differ; review before rebuilding')
    source_id = 'lmspeed-v3-lower80:' + hashlib.sha256(snapshot_path.read_bytes()).hexdigest()
    models, evidence = [], {}
    for mid, provider, version, slug, window, modalities, pin, pout, lifecycle, url in FACTS:
        scores, dimensions = {}, {}
        for snapshot in snapshots:
            dim = snapshot['dimension']
            record = snapshot['records'].get(slug)
            if record is not None and record['run_date'] > AS_OF:
                raise ValueError('future dated source')
            value = None
            if record and record['rating'] == '正式评级' and record['score'] is not None and record['uncertainty_80'] is not None:
                if not 0 <= record['score'] <= 100 or not 0 <= record['uncertainty_80'] <= 100:
                    raise ValueError('out of range classification score')
                value = float(max(Decimal(0), Decimal(str(record['score']))-Decimal(str(record['uncertainty_80']))))
            scores[dim] = value
            dimensions[dim] = dict(source_url=snapshot['source_url'], observation=record,
                                   decision_score=value, status='rated_lower80' if value is not None else 'unknown',
                                   missing_reason=None if value is not None else
                                   ('not_formally_rated' if record else 'not_present_in_retrieved_table'))
        pricing = dict(currency='USD', unit='per_1000000_tokens', source_url=url,
                       verified_on=AS_OF, provider_effective_date=None,
                       basis='standard uncached input and output, no batch/cache/tool surcharges',
                       exact_for_all_requests=True)
        if mid == 'claude-haiku-5-5':
            pricing.update(basis='upper envelope of published prompt-length tiers; not exact small-prompt invoice',
                           exact_for_all_requests=False,
                           tiers=[dict(prompt_tokens_max=100000, input=0.10, output=0.50),
                                  dict(prompt_tokens_min_exclusive=100000, input=0.50, output=2.50)])
        if provider == 'deepseek':
            pricing.update(basis='peak cache-miss upper envelope; off-peak and cached rates are lower',
                           exact_for_all_requests=False, provider_effective_date='2026-08-16T16:00:00Z',
                           off_peak=dict(input=pin/2, output=pout/2), peak=dict(input=pin, output=pout),
                           rate_schedule_source=DEEPSEEK_DOC,
                           schedule='peak weekdays 01:00-04:00 and 06:00-10:00 UTC excluding Chinese public holidays')
        evidence[mid] = dict(version=version, benchmark_slug=slug, version_source=url,
                             spec_source=url, provider_lifecycle=lifecycle,
                             supports_tools_source='https://platform.claude.com/docs/en/about-claude/pricing'
                             if provider == 'anthropic' else DEEPSEEK_DOC,
                             context_note='conservative decimal 1M/200K; runtime configured window must be rechecked',
                             declared_capabilities=['text_generation', 'tool_calling'] + (['image_input'] if 'image' in modalities else []),
                             availability=dict(status='unverified', last_successful_call=None,
                                               reason='User requested directory-only delivery; no execution verification'),
                             pricing=pricing, dimensions=dimensions)
        models.append(dict(model_id=mid, provider=provider, callable=False,
                           input_modalities=modalities, context_window_tokens=window, supports_tools=True,
                           pricing=dict(input_usd_per_1m=pin, output_usd_per_1m=pout),
                           quality_scores=scores, quality_source=source_id, price_date=AS_OF))
    validate_models(models)
    policy = dict(source_id=source_id, scale='LMSpeed V3 0..100, lower endpoint of reported central 80% interval',
                  minimum_quality=dict.fromkeys(LABELS, 50.0), allow_unknown_quality=False,
                  rated_only=True, threshold_basis='50 is the neutral V3 cohort reference (50+15*mu); an engineering reference rule, not validated task accuracy',
                  evidence_snapshot_sha256=hashlib.sha256(snapshot_path.read_bytes()).hexdigest(),
                  unknown_policy='reject; estimated, provisional, absent, unmatched version and missing intervals remain null',
                  no_cross_source_blending=True)
    target = ROOT / 'configs'
    target.mkdir(exist_ok=True)
    for name, data in [('models.json', models), ('model_sources.json', evidence), ('quality_policy.json', policy)]:
        (target/name).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(f'Built {len(models)} real documented models; execution status unverified; no API calls.')


if __name__ == '__main__':
    build()
