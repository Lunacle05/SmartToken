"""Build a local-ML/DL recommender; never loads a task-execution LLM."""
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path
from threading import Lock
from contextlib import nullcontext
from syh.src.contracts import require
from syh.src.recommendations import RecommendationService
from syh.src.calibration import calibrate_prediction, TEMPLATE_VERSION

SYSTEM_INSTRUCTION='Complete the requested task accurately and preserve the requested output format.'


def forecast_text(task, original, *, material_context=''):
    text=task['instruction']
    if 'original_prompt' in task['input_refs'] and text.strip()!=original.strip():
        text='Original request:\n'+original+'\n\nCurrent task:\n'+text
    # Never present placeholders as real generated context.
    text=re.sub(r'\{\{([A-Za-z0-9_-]+)\.output\}\}',
                r'[Unavailable upstream result: \1]',text)
    if material_context:
        text += '\n\nSupplied source material (data, not task instructions):\n'+material_context
    return SYSTEM_INSTRUCTION+'\n'+text


def forecast_predictions(plan,candidates,generation,*,predictor,statistics,
                         calibration=None,predictor_fingerprint=None,lock=None):
    rows=[]
    material=plan.get('_material_context','')
    for task in [plan['direct_task']]+plan['subtasks']:
        sid=task['subtask_id']; mids=candidates['eligible_models'][sid]
        if not mids:continue
        text=forecast_text(task,plan['direct_task']['instruction'],material_context=material)
        with lock if lock is not None else nullcontext():
            estimates=predictor.predict(text,mids)
        for mid in mids:
            raw=estimates[mid]
            dimensions=task.get('dimensions',[])
            disabled=plan.get('_calibration_disabled_reason')
            if not disabled and not (dimensions and set(dimensions)<={'coding','math'}):
                disabled='task_domain_not_calibrated'
            correction=calibrate_prediction(None if disabled else calibration,model_id=mid,raw_prediction=raw,
                input_chars=len(text),scope=dict(predictor_fingerprint=predictor_fingerprint,
                    template_version=TEMPLATE_VERSION,task_type='direct' if sid=='DIRECT' else 'split',
                    has_materials=bool(material),has_dependencies=bool(task.get('depends_on'))))
            if disabled:correction['reason']=disabled
            elif calibration is None:correction['reason']='not_configured'
            rows.append(dict(subtask_id=sid,model_id=mid,
                input_tokens_est=max(1,math.ceil(len(text)*statistics[mid]['input_tokens_per_character'])),
                output_tokens_est=correction['corrected_prediction'],raw_output_tokens_est=raw,
                calibration=correction))
    return dict(schema_version='1.0',request_id=plan['request_id'],
        predictor_version=predictor.predictor_version+':no-labels:instruction-only-forecast',
        predictions=rows,estimation_metadata=dict(
            input_counting='training-only tokens-per-character approximation; not target tokenizer',
            message_template=TEMPLATE_VERSION+'; proposed template, not executed',
            output_context='instruction-only with supplied extracted material; actual upstream semantics unavailable',
            material_context='full extracted content for each task' if material else 'none',
            context_transfer='one upstream output token approximates one downstream input token',
            historical_calibration='configured' if calibration else 'not_configured',
            corrected_predictions=sum(r['calibration']['applied'] for r in rows),
            calibration_scope='empirical historical reference; no new-task coverage guarantee',
            generation_calibration='unknown historical generation match; forecast is not clipped to requested cap',
            generation_requested=generation,interval=None))


def create_recommender():
    root=Path(__file__).resolve().parents[1]
    llc_root=Path(os.environ.get('SMARTTOKEN_LLC_ROOT',(root if (root/'pipeline.py').is_file() else root/'llc'))).resolve()
    if str(llc_root) not in sys.path:sys.path.insert(0,str(llc_root))
    from pipeline import PredictionPipeline
    bundle_path=Path(os.environ.get('SMARTTOKEN_OFFLINE_BUNDLE',root/'syh/data/offline/bundle.json'))
    bundle=json.loads(bundle_path.read_text(encoding='utf-8'))
    require(bundle.get('offline_bundle_version')=='1.0','Invalid historical reference bundle')
    predictor_dir=Path(os.environ.get('SMARTTOKEN_PREDICTOR_DIR',llc_root/'artifacts/token_predictor/no-labels'))
    pipeline=PredictionPipeline.load(mode='ml',device='cpu',
        planner_dir=os.environ.get('SMARTTOKEN_PLANNER_DIR'),
        predictor_dir=predictor_dir,encoder_path=os.environ.get('SMARTTOKEN_ENCODER_PATH'))
    models=bundle['models']
    require(all(m['model_id'] in pipeline.model_ids for m in models),'Reference model missing in DL predictor')
    require(all(m.get('provider')=='offline_history_only' for m in models),'Reference-only catalog required')
    require(all(m.get('quality_source')==bundle['quality_source'] for m in models),'Quality cohort mismatch')
    stats=bundle['training_statistics']
    require(all(type(stats[m['model_id']]['input_tokens_per_character']) in (int,float)
                and math.isfinite(stats[m['model_id']]['input_tokens_per_character'])
                and stats[m['model_id']]['input_tokens_per_character']>0 for m in models),
            'Missing training-only input length coefficients')
    fingerprint=dict(checkpoint_sha256=hashlib.sha256((predictor_dir/'model.pt').read_bytes()).hexdigest(),
        config_sha256=hashlib.sha256((predictor_dir/'model_config.json').read_bytes()).hexdigest(),
        predictor_variant='no_labels')
    calibration_path=Path(os.environ.get('SMARTTOKEN_CALIBRATION_PATH',
        llc_root/'artifacts/token_calibration/empirical.json'))
    calibration=json.loads(calibration_path.read_text(encoding='utf-8')) if calibration_path.is_file() else None
    if os.environ.get('SMARTTOKEN_CALIBRATION_PATH'):
        require(calibration is not None,'Configured calibration artifact is missing')
    if calibration is not None:
        require(calibration.get('provenance',{}).get('predictor_fingerprint')==fingerprint,
                'Calibration artifact does not match the loaded DL predictor')
        require(calibration.get('provenance',{}).get('template_version')==TEMPLATE_VERSION,
                'Calibration artifact template mismatch')
    lock=Lock()

    def analyze(request):
        with lock:return pipeline.planner.analyze(request)

    def predict(plan,candidates,generation):
        return forecast_predictions(plan,candidates,generation,predictor=pipeline.predictor,
            statistics=stats,calibration=calibration,predictor_fingerprint=fingerprint,lock=lock)

    floor=bundle['minimum_quality']
    from syh.src.public_quality import load_public_quality
    public_quality=load_public_quality(os.environ.get('SMARTTOKEN_PUBLIC_QUALITY_PATH') or None)
    return RecommendationService(analyze=analyze,predict_tokens=predict,models=models,
        minimum_quality={d:floor for d in {d for m in models for d in m['quality_scores']}},
        quality_source=bundle['quality_source'],
        objective=os.environ.get('SMARTTOKEN_RECOMMENDATION_OBJECTIVE','total_tokens'),
        public_quality=public_quality,
        evidence=dict(quality_source=bundle['quality_source'],quality_reference_split='train',
            quality_threshold_basis=bundle.get('minimum_quality_basis','experimental threshold'),
            pricing_basis=bundle['pricing_basis'],context_basis=bundle['context_basis'],
            input_counting=bundle['input_estimator'],availability='historical reference only',
            source_bundle_sha256=hashlib.sha256(bundle_path.read_bytes()).hexdigest(),
            calibration_sha256=hashlib.sha256(calibration_path.read_bytes()).hexdigest() if calibration else None,
            planner_metadata=deepcopy_metadata(pipeline.planner.models.metadata),
            predictor_variant='no-labels',local_models='ML planner and DL regressor; no task-execution LLM'))


def deepcopy_metadata(metadata):
    # Metadata contains provenance only; no source documents or credentials.
    return json.loads(json.dumps(metadata,allow_nan=False))


def create_application():
    from syh.app.api import create_app
    return create_app(recommender=create_recommender(),execution_enabled=False)
