"""Evaluate existing held-out historical labels; never execute recommended tasks."""
import argparse
from collections import defaultdict
from copy import deepcopy
import json
import math
from pathlib import Path
from syh.src.offline import OfflineRouting


def metrics(errors):
    return dict(mae=sum(abs(e) for e in errors)/len(errors),
                rmse=math.sqrt(sum(e*e for e in errors)/len(errors)),
                bias=sum(errors)/len(errors))


def evaluate(bundle, baseline_model='qwen3-8b'):
    # Outcomes are read only after the existing router has selected its models.
    router=OfflineRouting(bundle)
    router.policy.objective='total_tokens'
    routing=router.evaluate()
    samples={s['sample_id']:s for s in bundle['samples']}
    grouped=defaultdict(list); input_errors=[]; output_errors=[]; mean_errors=[]
    for sample in bundle['samples']:
        for prediction in sample['predictions']:
            mid=prediction['model_id']; observed=sample['outcomes'][mid]
            error=prediction['output_tokens_est']-observed['output_tokens']
            grouped[mid].append(error);output_errors.append(error)
            input_errors.append(prediction['input_tokens_est']-observed['input_tokens'])
            mean_errors.append(bundle['training_statistics'][mid]['output_tokens_mean']-observed['output_tokens'])
    output=metrics(output_errors)
    output['mean_baseline_mae']=metrics(mean_errors)['mae']
    rows=[]
    for row in routing['records']:
        sample=samples[row['sample_id']]
        outcome=sample['outcomes'].get(row['model_id'])
        reference=sample['outcomes'].get(baseline_model)
        rows.append(dict(row,historical_total_tokens=(outcome['input_tokens']+outcome['output_tokens']) if outcome else None,
                         baseline_model=baseline_model,
                         baseline_historical_total_tokens=(reference['input_tokens']+reference['output_tokens']) if reference else None,
                         baseline_historical_score=reference['score'] if reference else None))
    aggregates={}
    for priority in ('cost_first','balanced','quality_first'):
        subset=[r for r in rows if r['preference']==priority]
        paired=[r for r in subset if r['historical_total_tokens'] is not None and r['baseline_historical_total_tokens'] is not None]
        total=sum(r['historical_total_tokens'] for r in paired)
        baseline=sum(r['baseline_historical_total_tokens'] for r in paired)
        aggregates[priority]=dict(tasks=len(subset),selected=sum(r['model_id'] is not None for r in subset),
            paired_tasks=len(paired),historical_selected_total_tokens=total,
            historical_baseline_total_tokens=baseline,
            historical_token_reduction_rate=(baseline-total)/baseline if baseline else None,
            historical_selected_score_mean=sum(r['historical_score'] for r in paired)/len(paired) if paired else None,
            historical_baseline_score_mean=sum(r['baseline_historical_score'] for r in paired)/len(paired) if paired else None)
    return dict(evaluation_version='1.0',mode='historical_replay_only',inference_api_calls=0,
        predictor_version=bundle['predictor_version'],predictor_source='existing historical cached predictions',
        token_prediction=dict(record_count=len(output_errors),input=metrics(input_errors),output=output,
                              by_model={m:metrics(e) for m,e in grouped.items()}),
        routing_objective='total_tokens',routing_aggregates=aggregates,routing_records=rows,
        new_task_actual_tokens=None,split_end_to_end_quality=None,
        limitations=['Held-out display subset, not a new randomized production experiment.',
                     'Cached predictor is not necessarily the no-labels recommender variant.',
                     'Historical generation settings do not establish results for a new request.',
                     'Split simulation has no matching observed end-to-end outcomes.',
                     'No quality guarantee or calibrated per-request interval follows from this report.'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',type=Path,default=Path(__file__).resolve().parent/'data/offline/bundle.json')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=evaluate(json.loads(args.bundle.read_text(encoding='utf-8')))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps(dict(token_prediction=report['token_prediction'],routing_aggregates=report['routing_aggregates']),indent=2))

if __name__=='__main__':main()
