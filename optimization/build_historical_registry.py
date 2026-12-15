"""Build the train-only 50-head historical planning registry; no network calls."""
import argparse
import json
from pathlib import Path
from optimization.src.historical_registry import build_registry


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw-root',required=True,type=Path)
    parser.add_argument('--data-dir',required=True,type=Path)
    parser.add_argument('--catalog',required=True,type=Path)
    parser.add_argument('--capabilities',type=Path)
    parser.add_argument('--xroute-root',type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    bundle=build_registry(args.raw_root,args.data_dir,args.catalog,capability_path=args.capabilities,xroute_root=args.xroute_root)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(bundle,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps(dict(models=len(bundle['models']),priced=sum(m['input_usd_per_1m'] is not None for m in bundle['models']),
                         matched_train_records=bundle['provenance']['matched_train_records'],
                         common_cohort_questions=bundle['provenance']['common_priced_cohort_questions'],
                         registry_content_sha256=bundle['content_sha256'])))


if __name__=='__main__':main()
