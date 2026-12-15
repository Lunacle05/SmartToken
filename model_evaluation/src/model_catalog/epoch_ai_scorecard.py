"""Strict external native benchmark ledger, kept OUT of YJR hard-quality gating.

The Epoch AI model scorecard combines differently sourced benchmark results;
exact release matching is required, and a publication-date conflict is not
silently resolved by treating a similarly named model as identical.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path
from urllib.parse import urlparse

from model_evaluation.src.model_catalog.coverage_audit import DIMENSIONS

DATASET = 'EpochAI-Public-Model-Scorecard-v1-2026-11-23'


def _url(value):
    parsed = urlparse(value if isinstance(value, str) else '')
    if parsed.scheme != 'https' or parsed.hostname not in ('epoch.ai', 'www.epoch.ai'):
        raise ValueError('Epoch benchmark scorecard sources require epoch.ai HTTPS URL')
    return value


def load_epoch_ai_scorecard(path, *, model_ids, pin_file):
    path, pin_file = Path(path), Path(pin_file)
    if not path.is_file():
        return {}
    if not pin_file.is_file():
        raise ValueError('Epoch scorecard SHA-256 lock missing')
    raw = path.read_bytes()
    if len(raw) > 150_000:
        raise ValueError('Epoch scorecard too large')
    pin = json.loads(pin_file.read_text(encoding='utf-8'))
    if pin.get('dataset_id') != DATASET or pin.get('sha256') != sha256(raw).hexdigest():
        raise ValueError('Epoch scorecard SHA-256 mismatch')
    data = json.loads(raw.decode('utf-8-sig'))
    if data.get('schema_version') != '1.0' or data.get('dataset_id') != DATASET:
        raise ValueError('Epoch scorecard schema mismatch')
    models = data.get('models')
    if not isinstance(models, dict) or set(models) != set(model_ids):
        raise ValueError('Epoch scorecard candidates do not match catalog')
    for mid, row in models.items():
        if row.get('model_id') != mid or row.get('match_status') not in (
                'exact_release_family_and_version', 'catalog_alias_release_date_conflict',
                'no_new_comparable_metric'):
            raise ValueError('Invalid model identity in Epoch scorecard')
        if row.get('source_url') is not None:
            _url(row['source_url'])
        by_dim = row.get('dimensions')
        if not isinstance(by_dim, dict) or set(by_dim) != set(DIMENSIONS):
            raise ValueError('Epoch eight-dimensional structure incomplete')
        for dimension, entries in by_dim.items():
            if not isinstance(entries, list) or len(entries) > 5:
                raise ValueError('Invalid native benchmark list')
            if entries and row['match_status'] != 'exact_release_family_and_version':
                raise ValueError('Cannot assign scores to unverified version alias')
            for entry in entries:
                value = entry.get('value')
                if not isinstance(entry.get('benchmark'), str) or type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 100:
                    raise ValueError('Invalid Epoch benchmark name or percentage')
                if entry.get('unit') != 'percent' or entry.get('precision') != 'public_scorecard_integer_rounded' or entry.get('eligible_as_yjr_0_100_score') is not False:
                    raise ValueError('Epoch evidence cannot pass YJR quality threshold')
                if _url(entry.get('source_url')) != row['source_url']:
                    raise ValueError('Epoch model source and metric source differ')
    return deepcopy(models)
