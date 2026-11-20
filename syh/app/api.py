"""POST body is exactly frozen RunRequest. No upstream matrices in HTTP body."""
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from syh.src.contracts import ContractError, validate_request


def create_app(service=None):
    app = FastAPI(title='SmartToken SYH V1.0')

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
