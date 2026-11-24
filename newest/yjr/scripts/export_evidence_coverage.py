"""Offline YJR evidence coverage export; no provider calls and no synthetic scores."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from syh.src.reference_model_pool import load_reference_model_pool  # noqa: E402
from yjr.src.model_catalog.coverage_audit import export_coverage  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', default='yjr/data/catalog/research-audit', help='Target directory (not original source fixtures)')
    args = p.parse_args()
    models = load_reference_model_pool(ROOT / 'yjr/configs/models.json')
    result = export_coverage(models, ROOT / args.output)
    summary = result['summary']
    print(f"Models: {summary['models']}; 8D slots: {summary['total_slots']}; "
          f"any numeric evidence: {summary['numeric_evidence_any_source']}; "
          f"comparable independent measurements: {summary['same_protocol_independent_scores']}; "
          f"YJR historic scores: {summary['historic_source_verified_scores']}; "
          f"unquantified: {summary['not_yet_quantified_slots']}")
    print(f"Saved evidence audit to {ROOT / args.output}")


if __name__ == '__main__':
    main()
