"""Combine original Data A with user-accepted V0.5.1 rare3 annotations safely.

Run from SmartToken-main in Python 3.11 with pandas and pyarrow installed:
    python ly/scripts/prepare_v051_integrated_data.py

NEVER writes to the original pooled/reviewed Parquets, old frozen backends,
or the team's public TaskPlan protocol. All outputs are SHADOW/DIAGNOSTIC.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0,str(ROOT))
from ly.src.task_decomposer.v051_annotation_pipeline import prepare_v051, digest_file


def read_rows(path: Path):
    import pandas as pd
    if path.suffix.lower() == '.csv':
        return pd.read_csv(path,dtype=str,keep_default_na=False).to_dict('records')
    if path.suffix.lower() != '.parquet':
        raise ValueError(f"Expected CSV/Parquet, got {path}")
    try:
        return pd.read_parquet(path).to_dict('records')
    except ImportError as exc:
        raise RuntimeError('Install the project pandas + pyarrow requirements before reading Data A Parquet') from exc


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pool',type=Path,default=ROOT/'ly/data/annotations/dataA_pooled_with_external.parquet')
    p.add_argument('--reviewed',type=Path,default=ROOT/'ly/data/annotations/dataA_reviewed.parquet')
    p.add_argument('--rare-dir',type=Path,default=ROOT/'ly/data/annotations/v051/rare3')
    p.add_argument('--out-dir',type=Path,default=ROOT/'ly/data/annotations/v051/exports')
    args=p.parse_args()
    audit=prepare_v051(args.rare_dir,read_rows(args.pool),read_rows(args.reviewed),args.out_dir)
    audit['original_file_sha256']={str(p.name):digest_file(p) for p in (args.pool,args.reviewed)}
    audit['source_rare_exports_sha256']={str(p.name):digest_file(p) for p in args.rare_dir.glob('0[1-3]*_ALL_pool_review_candidates.csv')}
    (args.out_dir/'v051_shadow_manifest.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(audit,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
