"""Offline, exact-model public benchmark evidence; never a quality gate.

The registry preserves original scales and evaluation settings. Scores from
different cohorts are not averaged, normalized, ranked or filled in. An absent
record means unknown, not zero. See PUBLIC_QUALITY_20261121.md for the schema.
"""
from copy import deepcopy
from datetime import date
import json
import hashlib
import math
from pathlib import Path, PurePosixPath
import re
from urllib.parse import urlsplit

from syh.src.contracts import DIMENSIONS


DEFAULT_PATH = Path(__file__).resolve().parents[1] / 'data' / 'public_quality.json'
SOURCE_MODELS = {
    'llama-3.1-8b-instruct': 'meta-llama/Llama-3.1-8B-Instruct',
    'qwen3-8b': 'Qwen/Qwen3-8B',
    'deepseek-r1-distill-qwen-7b': 'deepseek-ai/DeepSeek-R1-Distill-Qwen-7B',
    'deephermes-3-llama-3-8b-preview': 'NousResearch/DeepHermes-3-Llama-3-8B-Preview',
    'gemma-2-9b-it': 'google/gemma-2-9b-it',
}
_TEXT_FIELDS = ('benchmark', 'metric', 'source_revision', 'setting',
                'comparability_group', 'source_locator')
_GROUP_FIELDS = ('dimension', 'benchmark', 'metric', 'scale_max', 'setting',
                 'source_url', 'source_revision')


def _check(condition, message):
    if not condition:
        raise ValueError('Invalid public quality registry: ' + message)


def _finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def _source_url_valid(value, source_model):
    if not isinstance(value, str) or any(c.isspace() for c in value):
        return False
    try:
        url = urlsplit(value)
        if url.scheme != 'https' or not url.hostname or url.username or url.password or url.port:
            return False
    except ValueError:
        return False
    # Deliberate allowlist: a new source needs review, not a guessed model alias.
    if url.hostname == 'huggingface.co':
        return url.path == '/' + source_model or url.path.startswith('/' + source_model + '/')
    if url.hostname == 'raw.githubusercontent.com':
        return (source_model.startswith('meta-llama/') and url.path.startswith('/meta-llama/llama-models/'))
    if url.hostname == 'arxiv.org':
        papers = {'Qwen/': '2505.09388', 'google/': '2408.00118', 'deepseek-ai/': '2501.12948'}
        return any(source_model.startswith(owner) and
                   re.fullmatch(r'/(?:html|pdf|abs)/' + paper.replace('.', r'\.') + r'v[1-9][0-9]*(?:\.pdf)?', url.path)
                   for owner, paper in papers.items())
    if url.hostname == 'ai.google.dev':
        return source_model.startswith('google/') and url.path == '/gemma/docs/core/model_card_2'
    return False


def load_public_quality(path=None):
    """Load and validate a frozen JSON registry without network or inference.

    Invalid source identity, malformed scores or contradictory comparison
    groups fail closed. The returned dict is owned by the caller; load once in
    the application factory. Every distinct source file is hashed once per
    load; missing or corrupted source bytes fail closed.
    """
    registry_path = Path(path if path is not None else DEFAULT_PATH)
    registry = json.loads(registry_path.read_text(encoding='utf-8'))
    _check(isinstance(registry, dict) and registry.get('schema_version') == '1.0', 'unsupported schema')
    records = registry.get('records')
    _check(isinstance(records, list), 'records must be a list')
    groups, identities = {}, set()
    for row in records:
        _check(isinstance(row, dict), 'record must be an object')
        model_id = row.get('model_id')
        _check(isinstance(model_id, str) and model_id in SOURCE_MODELS, 'unknown model ID')
        _check(row.get('source_model_id') == SOURCE_MODELS[model_id], 'source model identity mismatch')
        _check(isinstance(row.get('dimension'), str) and row['dimension'] in DIMENSIONS, 'unknown dimension')
        for key in _TEXT_FIELDS:
            _check(isinstance(row.get(key), str) and bool(row[key].strip()), 'missing ' + key)
        revision = row['source_revision']
        _check(re.fullmatch(r'(?:[0-9a-f]{40}|sha256:[0-9a-f]{64}|arxiv:\d{4}\.\d{4,5}v[1-9][0-9]*)', revision),
               'source revision must be a commit, content hash or versioned paper')
        _check(_source_url_valid(row.get('source_url'), row['source_model_id']), 'unreviewed or malformed primary source URL')
        retrieved = row.get('retrieved_on')
        _check(isinstance(retrieved, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', retrieved), 'invalid retrieved_on')
        try:
            date.fromisoformat(retrieved)
        except ValueError as exc:
            raise ValueError('Invalid public quality registry: invalid retrieved_on') from exc
        score, scale = row.get('score'), row.get('scale_max')
        _check(_finite(scale) and scale > 0, 'invalid scale_max')
        _check(_finite(score) and 0 <= score <= scale, 'invalid score')
        _check(row.get('evidence_status') == 'reference_only', 'public evidence must be reference_only')
        digest = row.get('snapshot_sha256')
        _check(isinstance(digest, str) and re.fullmatch(r'[0-9a-f]{64}', digest), 'invalid snapshot hash')
        if revision.startswith('sha256:'):
            _check(revision == 'sha256:' + digest, 'source revision and snapshot hash differ')
        elif revision.startswith('arxiv:'):
            _check(urlsplit(row['source_url']).hostname == 'arxiv.org' and
                   urlsplit(row['source_url']).path.rsplit('/', 1)[-1].removesuffix('.pdf') == revision[6:],
                   'source revision and paper URL differ')
        else:
            _check('/' + revision + '/' in urlsplit(row['source_url']).path,
                   'source URL must contain the exact commit revision')
        snapshot = row.get('snapshot_path')
        _check(isinstance(snapshot, str) and bool(snapshot) and '\\' not in snapshot and ':' not in snapshot,
               'invalid snapshot path')
        parts = PurePosixPath(snapshot)
        _check(not parts.is_absolute() and '..' not in parts.parts and
               parts.parts[0] == 'public_quality_sources' and len(parts.parts) > 1, 'invalid snapshot path')
        signature = tuple(row[key] for key in _GROUP_FIELDS)
        group = row['comparability_group']
        _check(group not in groups or groups[group] == signature, 'incompatible comparability group')
        groups[group] = signature
        identity = (model_id, row['dimension'], group)
        _check(identity not in identities, 'duplicate benchmark record')
        identities.add(identity)
    snapshot_hashes = {}
    source_root = (registry_path.parent / 'public_quality_sources').resolve()
    for row in records:
        source = (registry_path.parent / row['snapshot_path']).resolve()
        _check(source.is_relative_to(source_root), 'snapshot resolves outside source directory')
        if source not in snapshot_hashes:
            try:
                snapshot_hashes[source] = hashlib.sha256(source.read_bytes()).hexdigest()
            except OSError as exc:
                raise ValueError('Invalid public quality registry: missing or unreadable snapshot') from exc
        _check(snapshot_hashes[source] == row['snapshot_sha256'], 'source snapshot integrity mismatch')
    return registry


def evidence_for(registry, model_id, dimensions):
    """Return independent copies of exact-model records for requested dimensions.

    No alias, family, checkpoint, quantization or dimension fallback is allowed.
    The caller must use a registry returned by ``load_public_quality``. A missing
    registry is equivalent to unavailable evidence; it never implies eligibility.
    """
    if not registry or not isinstance(model_id, str) or model_id not in SOURCE_MODELS:
        return []
    requested = {dimensions} if isinstance(dimensions, str) else set(dimensions or ())
    return [deepcopy(row) for row in registry.get('records', [])
            if row['model_id'] == model_id and row['dimension'] in requested]
