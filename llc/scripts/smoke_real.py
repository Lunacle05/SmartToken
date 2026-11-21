"""Real artifact inference + live HTTP + optional Node gateway acceptance."""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import PredictionPipeline
from service import make_server


def http(url, body=None, headers=None):
    headers = dict(headers or {})
    if body is not None:
        headers['Content-Type'] = 'application/json'
    request = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers=headers)
    try:
        response = urllib.request.urlopen(request, timeout=120)
    except urllib.error.HTTPError as error:
        response = error
    data = response.read()
    return response.status, json.loads(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--encoder-path')
    parser.add_argument('--mode', choices=('ml', 'hybrid'), default='ml')
    parser.add_argument('--node', default=os.environ.get('SMARTTOKEN_NODE') or shutil.which('node'))
    parser.add_argument('--outdir', type=Path, required=True)
    args = parser.parse_args()
    if args.outdir.exists():
        parser.error('outdir already exists; use a fresh directory')
    args.outdir.mkdir(parents=True)
    pipeline = PredictionPipeline.load(encoder_path=args.encoder_path, mode=args.mode)
    report = {'tested_at_utc': datetime.now(timezone.utc).isoformat(), 'mode': args.mode,
              'models': len(pipeline.model_ids), 'real_models': True, 'execution_performed': False,
              'cases': [], 'http': {}, 'gateway': {'tested': False}}
    inputs = [
        ('english', 'Write a Python function to check whether an integer is prime.'),
        ('chinese', '计算从100增长到120的增长率，给出公式。'),
        ('dependent', '首先计算100到120的增长率，然后根据第一步结果解释变化。'),
    ]
    for name, prompt in inputs:
        result = pipeline.predict({'request_id': 'acceptance-' + name, 'original_prompt': prompt})
        rows = result['prediction_matrix']['predictions']
        assert len(rows) >= 50 and all(type(r['output_tokens_est']) is int and r['output_tokens_est'] > 0 for r in rows)
        (args.outdir / (name + '.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        report['cases'].append({'case': name, 'status': result['status'], 'rows': len(rows),
            'ready_for_optimization': result['ready_for_optimization'], 'pending': result['pending_predictions'],
            'planning_reasons': result['planning_audit']['reasons'],
            'llm_call_count': len(result['planning_audit'].get('llm_calls', []))})
    key = secrets.token_urlsafe(32)
    server = make_server(pipeline, key, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    api = 'http://127.0.0.1:' + str(server.server_address[1])
    auth = {'Authorization': 'Bearer ' + key}
    app = None
    try:
        status, _ = http(api + '/predict', {'original_prompt': inputs[0][1]})
        assert status == 401
        report['http']['unauthorized'] = status
        status, result = http(api + '/predict', {'request_id': 'http-native', 'original_prompt': inputs[0][1]}, auth)
        assert status == 200 and len(result['prediction_matrix']['predictions']) == 50
        report['http']['native_predict'] = {'status': status, 'rows': 50, 'prediction_status': result['status']}
        status, bundle = http(api + '/plans', {'prompt_id': 'http-front', 'original_prompt': inputs[0][1]}, auth)
        assert status == 200
        status, result = http(api + '/token-predictions', {'task_plans': bundle}, auth)
        assert status == 200 and len(result['estimates']) == 50
        report['http']['frontend_contract'] = {'status': status, 'rows': 50}
        if args.node:
            with socket.socket() as temporary:
                temporary.bind(('127.0.0.1', 0))
                port = temporary.getsockname()[1]
            password = secrets.token_urlsafe(24)
            env = os.environ.copy()
            env.update(HOST='127.0.0.1', PORT=str(port), SMARTSPACE_ACCESS_PASSWORD=password,
                ML_PLAN_SERVICE_URL=api + '/plans', ML_SERVICE_API_KEY=key,
                DL_TOKEN_SERVICE_URL=api + '/token-predictions', DL_SERVICE_API_KEY=key,
                DL_MODEL_POOL_SERVICE_URL=api + '/models')
            with open(args.outdir / 'gateway.log', 'w') as log:
                app = subprocess.Popen([args.node, str(ROOT / 'llm/server/index.js')], cwd=ROOT,
                    env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
            base = 'http://127.0.0.1:' + str(port)
            headers = {'Authorization': 'Basic ' + base64.b64encode(('smartspace:' + password).encode()).decode()}
            for _ in range(100):
                try:
                    status, _ = http(base + '/api/model-pool', headers=headers)
                    if status == 200:
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(.1)
            status, pool = http(base + '/api/model-pool', headers=headers)
            assert status == 200 and len(pool['models']) == 50
            status, bundle = http(base + '/api/plans', {'prompt_id': 'gateway-front', 'original_prompt': inputs[0][1]}, headers)
            assert status == 200
            status, prediction = http(base + '/api/token-predictions', {'task_plans': bundle}, headers)
            assert status == 200 and len(prediction['estimates']) == 50
            (args.outdir / 'gateway-task-plans.json').write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding='utf-8')
            (args.outdir / 'gateway-predictions.json').write_text(json.dumps(prediction, ensure_ascii=False, indent=2), encoding='utf-8')
            report['gateway'] = {'tested': True, 'status': 200, 'models': 50, 'rows': len(prediction['estimates'])}
    finally:
        if app:
            app.terminate()
            try:
                app.wait(timeout=10)
            except subprocess.TimeoutExpired:
                app.kill()
                app.wait()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    report['artifacts'] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in [
        ROOT / 'artifacts/planner/models.joblib', ROOT / 'artifacts/token_predictor/labels/model.pt']}
    (args.outdir / 'acceptance.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
