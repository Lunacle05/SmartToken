"""Safely run frozen V5/Candidate-C/Best8/Hybrid-H1 on v0.5.1 diagnostics.

The 124-row diagnostic labels are NOT independent Gold (Agents support=0).
Without --acknowledge-provisional-labels we write only predictions, not F1.
Best8/Hybrid requires explicit --acknowledge-v14-research.

Does not train, change any existing classifier weights, auto-select a production
backend, or alter the public TaskPlan V1.0 contract.
"""
from __future__ import annotations

import argparse,csv,json,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from ly.src.task_decomposer.v051_annotation_pipeline import LABELS, read_csv


def preflight_inputs(input_file:Path, labels_file:Path) -> dict:
    inputs=read_csv(input_file)
    labels=read_csv(labels_file)
    if not inputs or len(inputs)!=len(labels):
        raise ValueError('Diagnostic input/label rows must be nonempty and equal')
    inp={r.get('sample_id') for r in inputs}
    labs={r.get('sample_id') for r in labels}
    if len(inp)!=len(inputs) or len(labs)!=len(labels) or inp!=labs or None in inp or '' in inp:
        raise ValueError('Diagnostic sample_ids must be unique and identical')
    supports={dimension:0 for dimension in LABELS}
    for r in labels:
        for d in LABELS:
            if r.get(d) not in ('0','1'):
                raise ValueError(f'Invalid provisional {d} label in {r.get("sample_id")}')
            supports[d]+=int(r[d])
    return {'rows':len(inputs),'positive_support':supports,
            'has_agents_positive':bool(supports['agents']),
            'gold_status':'PROVISIONAL_RESEARCH_DIAGNOSTIC_NOT_BLIND_NOT_FOR_PROMOTION'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    diag_dir=ROOT/'ly/data/annotations/v051/diagnostic'
    p.add_argument('--inputs',type=Path,default=diag_dir/'01_four_backend_inputs_124_diagnostic.csv')
    p.add_argument('--provisional-labels',type=Path,
                   default=diag_dir/'02_provisional_reference_labels_124_NOT_GOLD.csv')
    p.add_argument('--outdir',type=Path,default=ROOT/'ly/experiments/v051_four_backend_diagnostic')
    p.add_argument('--models',nargs='+',default=['v5','candidate_c','best8','hybrid_h1'],
                   choices=['v5','candidate_c','best8','hybrid_h1'])
    p.add_argument('--acknowledge-provisional-labels',action='store_true')
    p.add_argument('--acknowledge-v14-research',action='store_true')
    args=p.parse_args()
    audit=preflight_inputs(args.inputs,args.provisional_labels)
    if any(model in ('best8','hybrid_h1') for model in args.models) and not args.acknowledge_v14_research:
        p.error('Best8/Hybrid require --acknowledge-v14-research; no model artifact will be modified')
    try:
        from ly.scripts.evaluate_frozen_backends import run
    except ImportError as exc:
        p.error(f'Missing classifier dependencies; install ly/requirements.txt: {exc}')
    result=run(args.inputs,args.provisional_labels if args.acknowledge_provisional_labels else None,
               args.models,args.outdir,allow_unverified_encoder=args.acknowledge_v14_research,
               gold_provenance='USER_ACCEPTED_PROVISIONAL_V051_NOT_INDEPENDENT_GOLD')
    result.update({'label_policy_version':'v0.5.1','preflight_v051':audit,
                   'production_backend_selected':False,
                   'prohibit_promotion_from_this_diagnostic':True,
                   'user_approval_scope':'PROVISIONAL_ANNOTATION_USE_FOR_RESEARCH_ONLY'})
    (args.outdir/'evaluation_manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if not audit['has_agents_positive']:
        print('WARNING: no Agents positive support; eight-way model promotion forbidden.',file=sys.stderr)

if __name__=='__main__':main()
