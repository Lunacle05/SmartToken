"""POST body is exactly frozen RunRequest. No upstream matrices in HTTP body."""
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from optimization.src.contracts import ContractError, validate_request
import os
from pathlib import Path
import re
from optimization.src.execution_view import execution_view


def create_app(service=None, offline=None, demo=None):
    app = FastAPI(title='SmartToken SYH V1.0')
    if offline is None:
        path=Path(os.environ.get('SMARTTOKEN_OFFLINE_BUNDLE',str(Path(__file__).resolve().parents[1]/'data/offline/bundle.json')))
        if path.is_file():
            from optimization.src.offline import OfflineRouting
            offline=OfflineRouting.load(path)
    if demo is None and offline is not None:
        from optimization.src.demo_service import DemoService
        demo=DemoService(offline.bundle,os.environ.get('SMARTTOKEN_DEMO_DB',str(Path(__file__).resolve().parents[1]/'logs/demo.sqlite3')))

    @app.post('/api/v1/demo/plan')
    def demo_plan(payload: dict):
        if demo is None:return JSONResponse(status_code=503,content=dict(error=dict(message='Demo 数据未配置')))
        try:return demo.plan(payload)
        except ContractError as exc:return JSONResponse(status_code=422,content=dict(error=dict(code=exc.code,message=str(exc))))

    @app.post('/api/v1/demo/simulate')
    def demo_simulate(payload: dict):
        if demo is None:return JSONResponse(status_code=503,content=dict(error=dict(message='Demo 数据未配置')))
        try:return demo.simulate(payload)
        except ContractError as exc:return JSONResponse(status_code=422,content=dict(error=dict(code=exc.code,message=str(exc))))

    @app.get('/api/v1/offline/catalog')
    def offline_catalog():
        if offline is None:
            return JSONResponse(status_code=503,content=dict(error=dict(code='OFFLINE_NOT_CONFIGURED',message='Build or configure the historical offline bundle')))
        return offline.catalog()

    @app.post('/api/v1/offline/routes')
    def offline_routes(request: dict):
        if offline is None:
            return JSONResponse(status_code=503,content=dict(error=dict(code='OFFLINE_NOT_CONFIGURED',message='Configure historical offline bundle')))
        try:
            return offline.preview(request)
        except ContractError as exc:
            return JSONResponse(status_code=422,content=dict(error=dict(code=exc.code,message=str(exc))))

    @app.post('/api/v1/routes')
    def routes(request: dict):
        # Separate presentation API; frozen RunRequest/Decision/RunResult unchanged.
        if service is None:
            return JSONResponse(status_code=503, content=dict(status='unavailable',
                error=dict(code='UPSTREAM_NOT_CONFIGURED', message='Configure SYH service')))
        try:
            return service.preview_routes(request)
        except ContractError as exc:
            return JSONResponse(status_code=422, content=dict(status='blocked',
                request_id=request.get('request_id'), error=dict(code=exc.code, message=str(exc))))
        except Exception:
            return JSONResponse(status_code=502, content=dict(status='blocked',
                error=dict(code='PREVIEW_UPSTREAM_ERROR', message='Check ML/DL service logs')))

    @app.get('/api/v1/runs/{request_id}/view')
    def run_view(request_id: str):
        # Loopback deployment only; gateway authenticates users. Do not
        # expose the entire journal or arbitrary request contents.
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,95}', request_id):
            return JSONResponse(status_code=422, content={'error':{'code':'INVALID_REQUEST_ID'}})
        try:
            return execution_view(service, request_id)
        except ContractError as exc:
            status = 404 if exc.code=='RUN_NOT_FOUND' else 409 if exc.code=='RUN_IN_PROGRESS' else 503 if exc.code=='UPSTREAM_NOT_CONFIGURED' else 422
            return JSONResponse(status_code=status, content={'error':{'code':exc.code,'message':str(exc)}})

    @app.post('/api/v1/run')
    def run(request: dict):
        try:
            validate_request(request)
        except (ContractError, KeyError, TypeError) as exc:
            return JSONResponse(status_code=422, content=dict(schema_version='1.0', request_id=request.get('request_id'), status='failed',
                error=dict(code='INVALID_REQUEST', message=str(exc), stage='api')))
        if service is None:
            return JSONResponse(status_code=503, content=dict(schema_version='1.0', request_id=request['request_id'], status='failed',
                error=dict(code='UPSTREAM_NOT_CONFIGURED', message='Inject LY/YJR/LLC services or explicitly start app.mock_api', stage='api')))
        if getattr(service, 'planning_only', False):
            return JSONResponse(status_code=409, content=dict(schema_version='1.0', request_id=request['request_id'], status='failed',
                error=dict(code='PLANNING_ONLY_NO_EXECUTION', message='任务规划模式不执行模型推理', stage='api')))
        result = service.run(request)
        if result.get('error', {}).get('code') in ('REQUEST_ID_CONFLICT', 'RUN_IN_PROGRESS'):
            return JSONResponse(status_code=409, content=result)
        return result

    return app


app = create_app()
