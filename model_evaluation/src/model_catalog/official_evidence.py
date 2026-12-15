"""Vendor-published benchmark ledger; deliberately separate from YJR quality scores.

A published benchmark is a measured *indicator* in its native unit, not a
normalized eight-dimensional capability score. It must never pass a YJR quality
threshold without a separately reviewed calibration and matching evaluation.
"""
from __future__ import annotations

from copy import deepcopy
import json
import math
from pathlib import Path
from urllib.parse import urlparse

DIMENSIONS = (
    'agents', 'coding', 'reasoning', 'knowledge', 'math',
    'multilingual', 'multimodal', 'instruction_following',
)
OFFICIAL_HOSTS = {
    'www.anthropic.com', 'anthropic.com', 'platform.claude.com',
    'api-docs.deepseek.com', 'deepseek.com', 'www.deepseek.com',
    'help.aliyun.com', 'qwenlm.github.io', 'assets.claude.com',
    'huggingface.co','github.com','raw.githubusercontent.com','arxiv.org','ar5iv.labs.arxiv.org',
    'openai.com','www.openai.com','cdn.openai.com','platform.openai.com','developers.openai.com',
    'deepmind.google','storage.googleapis.com','ai.google.dev','blog.google',
    'developers.googleblog.com','ai.meta.com','www.llama.com','llama.com',
    'nvidia.com','www.nvidia.com','docs.nvidia.com','build.nvidia.com',
    'docs.z.ai','z.ai','docs.bigmodel.cn','cdn.bigmodel.cn','openrouter.ai',
}
STATUSES = {
    'published_raw_benchmark', 'not_published_for_exact_version',
    'documented_capability_without_comparable_score',
    'older_version_only_no_current_score',
    'officially_unsupported_capability',
}


def _url(value):
    parsed = urlparse(value if isinstance(value, str) else '')
    if parsed.scheme != 'https' or parsed.hostname not in OFFICIAL_HOSTS:
        raise ValueError('Official evidence URL must be an approved primary-source HTTPS host')
    return value


def load_official_eight_dimension_evidence(path, *, model_ids):
    """Validate a *research-only* evidence ledger before attaching to candidates.

    A missing optional ledger is permitted to support stand-alone mock tests.
    An existing but malformed ledger is never silently accepted.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    if path.stat().st_size > 1_000_000:
        raise ValueError('Official benchmark ledger too large')
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    if data.get('schema_version') != '1.0' or tuple(data.get('dimensions',())) != DIMENSIONS:
        raise ValueError('Official benchmark ledger schema mismatch')
    records = data.get('models')
    if not isinstance(records, dict) or set(records) != set(model_ids):
        raise ValueError('Official benchmark ledger model coverage mismatch')
    output = {}
    for model_id, row in records.items():
        _url(row.get('version_source_url'))
        if not isinstance(row.get('provider_model_version'), str) or not row['provider_model_version']:
            raise ValueError('Official benchmark model version missing')
        by_dim = row.get('dimensions')
        if not isinstance(by_dim,dict) or set(by_dim) != set(DIMENSIONS):
            raise ValueError(f'Official benchmark eight-dimension coverage mismatch: {model_id}')
        for dim, entry in by_dim.items():
            if not isinstance(entry,dict) or entry.get('status') not in STATUSES:
                raise ValueError(f'Unrecognized official benchmark evidence status: {model_id}/{dim}')
            metrics = entry.get('benchmarks')
            if not isinstance(metrics,list) or len(metrics)>32:
                raise ValueError('Invalid raw benchmark list')
            if metrics and entry['status'] != 'published_raw_benchmark':
                raise ValueError('Measured raw benchmark must not be mislabeled')
            if not metrics and entry['status'] == 'published_raw_benchmark':
                raise ValueError('Published raw benchmark missing metrics')
            if entry.get('claim_source_url'):
                _url(entry['claim_source_url'])
            for metric in metrics:
                if not isinstance(metric,dict) or not isinstance(metric.get('benchmark'),str):
                    raise ValueError('Missing raw benchmark name')
                if metric.get('eligible_as_yjr_0_100_score') is not False:
                    raise ValueError('Uncalibrated provider evidence cannot become a YJR score')
                if metric.get('reported_for_version') != row['provider_model_version']:
                    raise ValueError('Raw metric version does not match configured provider snapshot')
                v=metric.get('value'); unit=metric.get('unit')
                if type(v) not in (float,int) or not math.isfinite(v) or v<0:
                    raise ValueError('Invalid raw benchmark score')
                if unit not in ('percent','benchmark_points') or (unit=='percent' and v>100):
                    raise ValueError('Invalid raw benchmark metric unit')
                _url(metric.get('source_url'))
        output[model_id] = deepcopy(row)
    return output
