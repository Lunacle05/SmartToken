"""Build + retrain missing Data B models from uploaded pool (SILVER demo).

Run from repository root on Python3.11 with requirements installed.
TRAINED-ON-SILVER results are not independent gold or original frozen weights.
"""
from __future__ import annotations
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def run(*args):
    print('RUN:',sys.executable,*args,flush=True)
    subprocess.run([sys.executable,*args],cwd=ROOT,check=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pooled',default='ly/data/annotations/dataA_pooled.parquet')
    a=p.parse_args()
    data='ly/data/annotations'
    models='ly/data/models/dataB_600'
    run('ly/scripts/build_dataB_600.py','--pooled',a.pooled)
    run('ly/scripts/train_structural_should_split.py','--data',f'{data}/dataB_600.parquet',
        '--out',f'{models}/structural_should_split_bundle.joblib')
    run('ly/scripts/train_boundary_gold_independent.py','--candidates',f'{data}/dataB_candidates_600.parquet',
        '--out',f'{models}/boundary_gold_independent_bundle.joblib')
    manifest={'status':'REBUILT_FROM_SILVER_DATA_NOT_ORIGINAL_FROZEN_MODEL',
              'source':a.pooled,'caution':'Synthetic composition + silver labels; no blind independent score',
              'models':[f'{models}/structural_should_split_bundle.joblib',f'{models}/boundary_gold_independent_bundle.joblib']}
    (ROOT/models/'PROVENANCE.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(manifest,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
