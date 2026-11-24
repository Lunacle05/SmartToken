"""Reproducible local HTTP/restart acceptance with Mock upstreams only."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from syh.src.mocks import load
from syh.src.reconcile import reconcile
from syh.src.run_store import SQLiteRunStore


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def verify(*, server_cli=False):
    root = Path(__file__).resolve().parent.parent
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with tempfile.TemporaryDirectory(prefix='smarttoken-http-') as tmp:
        database = Path(tmp)/'runs.sqlite3'
        env = dict(os.environ, SMARTTOKEN_SERVICE_FACTORY='syh.src.mocks:mock_service', SMARTTOKEN_RUN_DB=str(database))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        url = f'http://127.0.0.1:{port}'

        def start():
            command = ([sys.executable, '-m', 'syh.server', 'serve', '--mock'] if server_cli else
                       [sys.executable, '-m', 'uvicorn', 'syh.app.runtime_api:create_application', '--factory'])
            process = subprocess.Popen(command + ['--host', '127.0.0.1', '--port', str(port)], cwd=root, env=env,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            try:
                for _ in range(50):
                    if process.poll() is not None:
                        raise RuntimeError('Local Mock server exited during startup')
                    try:
                        with opener.open(url+'/openapi.json', timeout=1):
                            return process
                    except (OSError, urllib.error.URLError):
                        time.sleep(.1)
                raise RuntimeError('Local Mock server startup timed out')
            except BaseException:
                stop(process)
                raise

        def post(payload):
            req = urllib.request.Request(url+'/api/v1/run', data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
            try:
                with opener.open(req, timeout=10) as response:
                    return response.status, json.load(response)
            except urllib.error.HTTPError as response:
                return response.code, json.load(response)

        request = load('01_')
        process = start()
        try:
            status, first = post(request)
            if status != 200 or first['status'] != 'completed':
                raise RuntimeError('HTTP Mock workflow did not complete')
            if post(request) != (200, first):
                raise RuntimeError('Duplicate request did not reuse result')
            if post(dict(request, original_prompt='changed request'))[0] != 409:
                raise RuntimeError('Changed payload did not conflict')
            bad = deepcopy(request); bad['request_id'] = 'bad-budget'; bad['constraints']['budget_usd'] = -1
            if post(bad)[0] != 422:
                raise RuntimeError('Invalid request was not rejected')
            zero = deepcopy(request); zero['request_id'] = 'zero-budget'; zero['constraints']['budget_usd'] = 0
            zero_status, zero_result = post(zero)
            if zero_status != 200 or zero_result['status'] != 'failed' or zero_result['actual_total_cost_usd'] != 0:
                raise RuntimeError('Zero-budget workflow did not stop cleanly')
        finally:
            stop(process)
        process = start()
        try:
            if post(request) != (200, first):
                raise RuntimeError('Restart did not reuse persisted result')
        finally:
            stop(process)
        store = SQLiteRunStore(database)
        row = store.inspect(request['request_id'])
        zero_row = store.inspect('zero-budget')
        if any(e['kind'] == 'call_started' for e in zero_row['events']):
            raise RuntimeError('Zero-budget run issued a model call')
        catalog = next(e['models'] for e in row['events'] if e['kind'] == 'catalog_snapshot')
        accounting = reconcile(row['result'], catalog, events=row['events'])
        if accounting['recorded_attempts'] != 2:
            raise RuntimeError('Unexpected Mock call count after duplicate and restart')
        return dict(mock_only=True, python=platform.python_version(), live_http=True, server_cli=server_cli,
                    completed_status=status, duplicate_cached=True, conflicting_payload_http=409,
                    invalid_request_http=422, zero_budget_calls=0, restart_cached=True,
                    total_mock_calls=2, accounting=accounting, server_stopped=True)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path('syh/logs/live-http.json'))
    parser.add_argument('--server-cli', action='store_true', help='verify the deployment CLI entry point')
    args = parser.parse_args(argv)
    try:
        report = dict(passed=True, **verify(server_cli=args.server_cli))
    except Exception as exc:
        report = dict(passed=False, mock_only=True, error=f'{type(exc).__name__}: {exc}')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
