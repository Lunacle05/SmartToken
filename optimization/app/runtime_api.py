"""uvicorn optimization.app.runtime_api:create_application --factory

SMARTTOKEN_SERVICE_FACTORY=your_integration_module:create_service
The factory supplies RunService using LY/YJR/LLC callbacks. No provider SDK here.
"""
from importlib import import_module
import os
from pathlib import Path
from optimization.app.api import create_app
from optimization.src.run_store import SQLiteRunStore
from optimization.src.service import RunService


def create_application():
    target = os.environ.get('SMARTTOKEN_SERVICE_FACTORY', '')
    if not target:
        return create_app()
    module, separator, name = target.partition(':')
    if not separator or not module or not name:
        raise ValueError('SMARTTOKEN_SERVICE_FACTORY must be module:function')
    service = getattr(import_module(module), name)()
    if not isinstance(service, RunService):
        raise TypeError('Service factory must return RunService')
    default_path = Path(__file__).resolve().parents[1] / 'logs/real_runs.sqlite3'
    service.run_store = SQLiteRunStore(os.environ.get('SMARTTOKEN_RUN_DB', str(default_path)))
    return create_app(service)
