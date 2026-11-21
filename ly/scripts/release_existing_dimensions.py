"""Summarize existing frozen 8D predictions vs 6D subset, without retraining.

The included V0.5.1 research labels are AI-assisted and were used in model
research; do not present these as a new independent human-only blind score.

 python ly/scripts/release_existing_dimensions.py --out-dir ly/release_evidence
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from ly.scripts.score_frozen_predictions import score

PRED=ROOT / 'ly/data/datasets/v051_320/frozen_four_backend_eval_PRE_SPM_FIX/research_test_predictions.csv'
GOLD=ROOT / 'ly/data/datasets/v051_320/TEST_GOLD_PRIVATE/test_labels.csv'
SIX=['coding','math','reasoning','knowledge','multimodal','multilingual']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out-dir',type=Path,default=ROOT/'ly/release_evidence')
    args=parser.parse_args()
    snapshot=score(PRED,GOLD)
    summary={'evidence_type':'FROZEN_48_CASE_AI_ASSISTED_RESEARCH_TEST_NOT_BLIND',
             'prediction_sha256':snapshot['prediction_sha256'],
             'gold_sha256':snapshot['gold_sha256'],
             'excluded_from_six':['agents','instruction_following'], 'models':{}}
    for model,metrics in snapshot['models'].items():
        subset=sum(metrics['dimensions'][name]['f1'] for name in SIX)/len(SIX)
        summary['models'][model]={
            'sample_count':metrics['sample_count'],
            'macro_f1_8d':round(metrics['macro_f1'],6),
            'macro_f1_6d_subset':round(subset,6),
            'this_is_metric_subset_not_model_improvement':True,
            'by_dimension':{d:{k:val for k,val in m.items() if k in
                             {'precision','recall','f1','tp','fp','fn','positive_support'}}
                            for d,m in metrics['dimensions'].items()}}
    args.out_dir.mkdir(parents=True,exist_ok=True)
    (args.out_dir/'eight_vs_six_existing_research.json').write_text(
        json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for name,m in summary['models'].items():
        print(name,'8D Macro-F1',m['macro_f1_8d'],'6D-only Macro-F1',m['macro_f1_6d_subset'])
    print('Metrics are existing research evidence only; eight-dimensional schema is unchanged.')

if __name__=='__main__':main()
