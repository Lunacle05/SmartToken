from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent

def handle():
    ap=argparse.ArgumentParser(description='LY Best8: five V14 heads + three V5 heads (research only)')
    ap.add_argument('--artifacts',type=Path,default=ROOT/'artifacts',help='Verified artifacts path')
    sub=ap.add_subparsers(dest='action',required=True)
    ver=sub.add_parser('verify',help='Recompute 5 original OOF F1; audit 3 V5 report values')
    ver.add_argument('--out',type=Path,default=ROOT/'results'/'historical_verification.json')
    sm=sub.add_parser('smoke',help='Load 8 frozen heads and test 384D inference')
    pc=sub.add_parser('predict-cached',help='Predict using supplied already encoded embeddings')
    pc.add_argument('--input',required=True,type=Path,help='CSV with sample_id and prompt')
    pc.add_argument('--research-npy',required=True,type=Path,help='N x 384 V12 research embeddings aligned to CSV')
    pc.add_argument('--v5-npy',type=Path,help='N x 384 V5 embeddings aligned to CSV')
    pc.add_argument('--accept-unverified-shared-embedding',action='store_true',help='Research only: use V12 embedding for both kinds of heads')
    pc.add_argument('--out',type=Path,required=True)
    pv=sub.add_parser('predict-live',help='Experimental live prediction, parity NOT established')
    pv.add_argument('--input',required=True,type=Path,help='CSV with sample_id and prompt')
    pv.add_argument('--encoder-dir',required=True,type=Path,help='Extracted original V5 SentenceTransformer directory')
    pv.add_argument('--accept-unverified-encoder',action='store_true',help='ACK research-only tokenizer parity and preprocessing risk')
    pv.add_argument('--device',default='cpu')
    pv.add_argument('--out',type=Path,required=True)
    ex=sub.add_parser('extract-v5',help='Extract original tokenizer and model weights from V5 archive')
    ex.add_argument('--v5-zip',type=Path,required=True)
    ex.add_argument('--out',type=Path,default=ROOT/'models'/'v5_encoder')
    ev=sub.add_parser('evaluate',help='Evaluate frozen prediction CSV against independent eight-label Gold')
    ev.add_argument('--predictions',type=Path,required=True)
    ev.add_argument('--gold',type=Path,required=True)
    ev.add_argument('--out',type=Path,required=True)
    ev.add_argument('--allow-historical-overlap',action='store_true',help='Diagnostic only, NOT a blind test')
    rt=sub.add_parser('refit-v14',help='Refit V14 research heads from 3037 verified cached dev rows')
    rt.add_argument('--out',type=Path,default=ROOT/'results'/'refit_v14_from_v19_DEV_ONLY.joblib')
    opts=ap.parse_args()
    if opts.action=='verify':
        from .verify import verify_historical,save_json
        report=verify_historical(opts.artifacts)
        save_json(opts.out,report)
        print('Historical evidence check: PASS; independent unified score: NOT CLAIMED')
        for label,info in report['per_label'].items():
            print(f'  {label:24s} F1 {info["f1"]:.2%} [{"OOF rescore" if "RECOMPUTED" in info["source"] else "V5 report audit"}]')
        print('Report:',opts.out)
    elif opts.action=='smoke':
        from .model import UnifiedBest8
        from .data import load_development
        import numpy as np
        d=load_development(opts.artifacts)
        model=UnifiedBest8(opts.artifacts)
        p,pred=model.predict(d['texts'][:5],d['E'][:5],accept_unverified_shared_embedding=True)
        assert p.shape==pred.shape==(5,8)
        assert np.isfinite(p).all() and np.isin(pred,[0,1]).all()
        print('PASS: loaded and invoked all 8 heads; 5 input rows; research-only reused embedding')
        print('NOT a same-split F1 test; V5/V12 embedding parity unresolved')
    elif opts.action in ('predict-cached','predict-live'):
        import pandas as pd
        import numpy as np
        from .model import UnifiedBest8
        from .constants import LABELS
        df=pd.read_csv(opts.input,low_memory=False)
        if not {'sample_id','prompt'}.issubset(df.columns):
            raise ValueError('Input CSV needs sample_id,prompt columns')
        if df['sample_id'].duplicated().any() or df['prompt'].isna().any():
            raise ValueError('Duplicate IDs or missing prompts')
        if opts.action=='predict-cached':
            er=np.load(opts.research_npy,allow_pickle=False)
            ev=np.load(opts.v5_npy,allow_pickle=False) if opts.v5_npy else None
            accept=opts.accept_unverified_shared_embedding
        else:
            from .encoder import embed_live
            er,ev=embed_live(df['prompt'].astype(str).tolist(),opts.encoder_dir,
                   accept_unverified_parity=opts.accept_unverified_encoder,device=opts.device)
            accept=False
        model=UnifiedBest8(opts.artifacts)
        proba,pred=model.predict(df['prompt'].astype(str).to_list(),er,ev,
                                  accept_unverified_shared_embedding=accept)
        out=pd.DataFrame({'sample_id':df['sample_id'],'prompt':df['prompt']})
        for j,label in enumerate(LABELS):
            out['p_'+label]=proba[:,j]
            out['pred_'+label]=pred[:,j]
            out['threshold_'+label]=model.threshold_for(label)
            out['source_'+label]=model.source_for(label)
        opts.out.parent.mkdir(parents=True,exist_ok=True)
        out.to_csv(opts.out,index=False)
        print('Saved',len(out),'research-only predictions:',opts.out)
        print('NOTE: no validated 8-head F1 without separate, frozen Gold labels')
    elif opts.action=='extract-v5':
        from .encoder import extract_v5
        path=extract_v5(opts.v5_zip,opts.out)
        print('Original V5 tokenizer + weights verified:',path)
        print('Encoder parity with V12 research is still NOT verified')
    elif opts.action=='evaluate':
        from .evaluate import evaluate_predictions
        from .verify import save_json
        report=evaluate_predictions(opts.predictions,opts.gold,opts.artifacts,
                    allow_historical_overlap=opts.allow_historical_overlap)
        save_json(opts.out,report)
        print('New score:',json.dumps({k:report[k] for k in ('status','rows','macro_f1','micro_f1','exact_match')},ensure_ascii=False))
    elif opts.action=='refit-v14':
        from .refit import refit_v14
        print(json.dumps(refit_v14(opts.artifacts,opts.out),ensure_ascii=False,indent=2))
    else:raise RuntimeError('Unknown CLI action')

if __name__=='__main__':
    handle()
