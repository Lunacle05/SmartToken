"""Audited independent same-protocol measurements for planning, NOT certified task quality.

LiveBench category averages are source-native 0..100 benchmark results, not
YJR's LMSpeed lower-80 historic quality scores. Never merge scales, claim
coverage for unrelated dimensions, or treat benchmark evidence as execution.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path

DIMENSIONS = ('agents', 'coding', 'reasoning', 'knowledge', 'math',
              'multilingual', 'multimodal', 'instruction_following')
EVALUATED = frozenset(('coding', 'reasoning', 'math', 'instruction_following'))
PROTOCOL = 'LiveBench-v1-2026-06-25-category-mean'
SOURCE = 'https://livebench.ai/v1/'


def load_independent_eight_dimension_evidence(path, *, model_ids, pin_file=None):
    """Validate one public research snapshot against exact catalog model IDs.

    A missing optional snapshot is tolerated by isolated tests; a broken or
    changed supplied snapshot never silently replaces the quality evidence.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    raw = path.read_bytes()
    if len(raw) > 200_000:
        raise ValueError('Independent evidence snapshot exceeds size limit')
    if pin_file is not None:
        pin_path = Path(pin_file)
        if not pin_path.is_file():
            raise ValueError('Independent evidence SHA-256 pin is missing')
        policy = json.loads(pin_path.read_text(encoding='utf-8'))
        if policy.get('protocol') != PROTOCOL or policy.get('sha256') != sha256(raw).hexdigest():
            raise ValueError('Independent benchmark snapshot SHA-256 mismatch')
    data = json.loads(raw.decode('utf-8-sig'))
    if data.get('schema_version') != '1.0' or data.get('protocol') != PROTOCOL or data.get('source_url') != SOURCE:
        raise ValueError('Independent benchmark schema/protocol mismatch')
    records = data.get('models')
    if not isinstance(records, dict) or set(records) != set(model_ids):
        raise ValueError('Independent benchmark model set mismatch')
    output = {}
    for model_id, row in records.items():
        if not isinstance(row, dict) or row.get('model_id') != model_id:
            raise ValueError('Independent benchmark model ID mismatch')
        if row.get('evidence_status') not in ('matched_research_label', 'no_exact_protocol_result'):
            raise ValueError('Invalid independent benchmark evidence status')
        dims = row.get('dimensions')
        if not isinstance(dims, dict) or set(dims) != set(DIMENSIONS):
            raise ValueError('Independent benchmark must retain all eight dimension slots')
        if not isinstance(row.get('evaluated_label'), str):
            raise ValueError('Independent benchmark evaluated label missing')
        for dim, score in dims.items():
            if score is None:
                continue
            if dim not in EVALUATED or row['evidence_status'] != 'matched_research_label':
                raise ValueError('Unreviewed dimension cannot be assigned a LiveBench score')
            if type(score) not in (float, int) or not math.isfinite(score) or not 0 <= score <= 100:
                raise ValueError('Invalid LiveBench category score')
        output[model_id] = deepcopy(row)
    return output
