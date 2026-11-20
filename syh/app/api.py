"""POST body is exactly frozen RunRequest. No upstream matrices in HTTP body."""
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from syh.src.contracts import ContractError, validate_request
import os
from pathlib import Path


def create_app(service=None, offline=None):
    app = FastAPI(title='SmartToken SYH V1.0')
    if offline is None:
        path=Path(os.environ.get('SMARTTOKEN_OFFLINE_BUNDLE',str(Path(__file__).resolve().parents[1]/'data/offline/bundle.json')))
        if path.is_file():
            from syh.src.offline import OfflineRouting
            offline=OfflineRouting.load(path)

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
        result = service.run(request)
        if result.get('error', {}).get('code') in ('REQUEST_ID_CONFLICT', 'RUN_IN_PROGRESS'):
            return JSONResponse(status_code=409, content=result)
        return result

    return app


app = create_app()
