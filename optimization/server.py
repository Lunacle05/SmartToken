"""Check, serve and run a configured SYH service on the deployment machine."""
import argparse
from contextlib import closing
from importlib import import_module, metadata
import json
import os
from pathlib import Path
import platform
import sqlite3
import tempfile

from optimization.src.contracts import validate_models, validate_request
from optimization.src.optimizer.costs import validate_policy
from optimization.src.reconcile import reconcile
from optimization.src.run_store import SQLiteRunStore
from optimization.src.service import RunService


def load_service(mock=False):
    target = 'optimization.src.mocks:mock_service' if mock else os.environ.get('SMARTTOKEN_SERVICE_FACTORY', '')
    module, separator, function = target.partition(':')
    if not separator or not module or not function:
        raise ValueError('Set SMARTTOKEN_SERVICE_FACTORY to the server integration module:function')
    service = getattr(import_module(module), function)()
    if not isinstance(service, RunService):
        raise TypeError('Integration factory must return RunService')
    validate_models(service.models)
    validate_policy(service.policy, service.models)
    for name in ('analyze', 'filter_candidates', 'predict_tokens', 'build_messages',
                 'count_input_tokens', 'is_feasible'):
        if not callable(getattr(service, name, None)):
            raise TypeError(f'Integration callback is missing: {name}')
    if not getattr(service, 'planning_only', False) and not callable(getattr(service.adapter, 'call_llm', None)):
        raise TypeError('LLC Adapter.call_llm is missing')
    return service


def database_path(mock):
    default = 'optimization/logs/server-mock.sqlite3' if mock else 'optimization/logs/server-real.sqlite3'
    return Path(os.environ.get('SMARTTOKEN_RUN_DB', default)).resolve()


def preflight(service, database, mock):
    database.parent.mkdir(parents=True, exist_ok=True)
    # Verify writes and SQLite transactions in the deployment directory.
    # Keep the real journal unopened during a readiness check.
    with tempfile.TemporaryDirectory(prefix='.syh-check-', dir=database.parent) as directory:
        probe = SQLiteRunStore(Path(directory) / 'probe.sqlite3')
        with closing(probe.connect()) as connection:
            connection.execute('SELECT 1')
    packages = {name: metadata.version(name) for name in ('fastapi', 'uvicorn', 'httpx')}
    return dict(passed=True, mode='mock' if mock else 'configured',
                python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                packages=packages, database=str(database),
                catalog_model_ids=[model['model_id'] for model in service.models],
                callable_model_ids=[model['model_id'] for model in service.models if model['callable']],
                check_scope='configuration, imports and temporary SQLite write',
                model_calls_verified=False,
                workflow_mode='plan_only' if getattr(service,'planning_only',False) else 'execute')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'serve', 'run'))
    parser.add_argument('--mock', action='store_true', help='explicitly use SYH Mock callbacks')
    parser.add_argument('--request', type=Path, help='frozen RunRequest JSON; required for run')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args(argv)
    if args.action == 'run' and args.request is None:
        parser.error('run requires --request')
    if not 1 <= args.port <= 65535:
        parser.error('port must be between 1 and 65535')
    try:
        service = load_service(args.mock)
        database = database_path(args.mock)
        report = preflight(service, database, args.mock)
    except Exception as exc:
        # Callback/import exceptions may contain provider credentials. Keep stdout safe.
        print(json.dumps(dict(passed=False, stage='configuration', error_type=type(exc).__name__,
                              message='Check factory imports, callback configuration, dependencies and database directory.')))
        return 1
    if args.action == 'check':
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    service.run_store = SQLiteRunStore(database)
    if args.action == 'serve':
        import uvicorn
        from optimization.app.api import create_app
        uvicorn.run(create_app(service), host=args.host, port=args.port)
        return 0
    request = json.loads(args.request.read_text(encoding='utf-8'))
    validate_request(request)
    if getattr(service,'planning_only',False):
        print(json.dumps({'status':'blocked','code':'PLANNING_ONLY_NO_EXECUTION',
                          'message':'Use POST /api/v1/routes for the planning result'},
                         ensure_ascii=False))
        return 2
    result = service.run(request)
    saved = service.run_store.inspect(request['request_id'])
    if saved['state'] != 'finished' or result != saved['result']:
        print(json.dumps(dict(mode='mock' if args.mock else 'configured', result=result),
                         ensure_ascii=False, indent=2))
        return 2
    snapshot = next(event['models'] for event in saved['events'] if event['kind'] == 'catalog_snapshot')
    accounting = reconcile(result, snapshot, events=saved['events'])
    print(json.dumps(dict(mode='mock' if args.mock else 'configured', result=result,
                          accounting=accounting), ensure_ascii=False, indent=2))
    return 0 if result['status'] == 'completed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
