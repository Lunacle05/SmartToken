"""Verify or explicitly regenerate a policy-specific theoretical candidate fixture.

The original frozen historical CandidateMatrix.theoretical.json stays unchanged.
An explicit --write produces a NEW, derived fixture for the current policy.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from yjr.src.model_catalog.real_catalog import RealCatalog, ROOT  # noqa: E402
from syh.src.optimizer.dimension_policy import NONBLOCKING_QUALITY_DIMENSIONS  # noqa: E402

OUTPUT = ROOT / 'data/catalog/CandidateMatrix.theoretical.current_policy.json'
LOCK = ROOT / 'configs/current_theoretical_fixture_lock.json'
INPUTS = (
    ROOT / 'configs/quality_policy.json',
    PROJECT_ROOT / 'syh/src/optimizer/dimension_policy.py',
    ROOT / 'data/catalog/TaskPlan.user_request.json',
    ROOT / 'configs/models.json',
)


def calculate():
    catalog = RealCatalog()
    plan = json.loads((ROOT / 'data/catalog/TaskPlan.user_request.json').read_text(encoding='utf-8'))
    matrix = catalog.theoretical_candidate_matrix(plan)
    lock = {
        'schema_version': '1.0',
        'purpose': 'derived theoretical routing fixture, not benchmark evidence',
        'source_snapshot_sha256': catalog.rules['evidence_snapshot_sha256'],
        'routing_nonblocking_dimensions': sorted(NONBLOCKING_QUALITY_DIMENSIONS),
        'input_sha256': {
            str(path.relative_to(PROJECT_ROOT)).replace('\\', '/'): sha256(path.read_bytes()).hexdigest()
            for path in INPUTS
        },
        'matrix_sha256': sha256((json.dumps(matrix, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8')).hexdigest(),
    }
    return matrix, lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Only after reviewed policy changes')
    args = parser.parse_args()
    matrix, lock = calculate()
    if args.write:
        OUTPUT.write_text(json.dumps(matrix, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        LOCK.write_text(json.dumps(lock, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('Wrote current-policy derivative; historical frozen fixture is unmodified.')
        return
    if not OUTPUT.exists() or not LOCK.exists():
        raise SystemExit('Missing current-policy fixture or lock')
    if json.loads(OUTPUT.read_text(encoding='utf-8')) != matrix:
        raise SystemExit('Current-policy matrix drift')
    if json.loads(LOCK.read_text(encoding='utf-8')) != lock:
        raise SystemExit('Current-policy lock drift')
    print('Current policy fixture, pinned inputs and source hash verified.')


if __name__ == '__main__':
    main()
