"""Local-only LLC /api/plans -> actual LY bridge.

Run with: uvicorn machine_learning.integration.ml_api:app --host 127.0.0.1 --port 8123
Set ML_PLAN_SERVICE_URL=http://127.0.0.1:8123/plans in LLC's Node server.
"""
from __future__ import annotations

import os
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import JSONResponse
from machine_learning.src.task_decomposer.adapter import AdapterError
from .bridge import PlannerBridge, bridge_from_environment, artifact_status, ConfigurationBlocked

app = FastAPI(title='SmartToken LY planning bridge', version='0.1.0')
_bridge: PlannerBridge | None = None


def _check_auth(authorization: str | None):
    secret=os.getenv('SMARTTOKEN_ML_GATEWAY_TOKEN')
    if secret and authorization != f'Bearer {secret}':
        raise HTTPException(status_code=401,detail='Unauthorized')


def _get_bridge() -> PlannerBridge:
    global _bridge
    if _bridge is None:
        _bridge = bridge_from_environment()
    return _bridge


@app.get('/health')
def health():
    status = artifact_status()
    from .bridge import DATA_B_SHOULD_SPLIT, DATA_B_BOUNDARY
    return dict(status='AVAILABLE_CODE', model_files=status,
                original_data_b_splitter_available=DATA_B_SHOULD_SPLIT.is_file() and DATA_B_BOUNDARY.is_file(),
                note='Asset readiness only; live inference and LLM provider are separate checks')


@app.post('/task-plan')
def task_plan(payload: dict, authorization: str | None = Header(default=None)):
    """Canonical TaskPlan V1.0 endpoint for YJR/LLC/SYH: Direct preserved."""
    _check_auth(authorization)
    try:
        return _get_bridge().analyze(payload)
    except ConfigurationBlocked as exc:
        return JSONResponse(status_code=503,content={'error':str(exc),'code':'MODEL_OR_RUNTIME_NOT_READY'})
    except (ValueError,KeyError,TypeError) as exc:
        return JSONResponse(status_code=422,content={'error':str(exc),'code':'INVALID_REQUEST_OR_PLAN'})


@app.post('/plans')
def plans(payload: dict, authorization: str | None = Header(default=None)):
    _check_auth(authorization)
    try:
        return _get_bridge().llc_plans(payload)
    except AdapterError as exc:
        return JSONResponse(status_code=422,content={'error':str(exc),'code':exc.code})
    except ConfigurationBlocked as exc:
        return JSONResponse(status_code=503,content={'error':str(exc),'code':'MODEL_OR_RUNTIME_NOT_READY'})
    except (ValueError,KeyError,TypeError) as exc:
        return JSONResponse(status_code=422,content={'error':str(exc),'code':'INVALID_REQUEST_OR_PLAN'})
    # Other exceptions should be visible to operators as genuine failures;
    # never return a synthetic plan or fabricated confidence.
