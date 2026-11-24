"""Local HTTP proxy smoke: SYH mock + actual LLC Node gateway (NO real model)."""
import base64
from contextlib import closing
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT=Path(__file__).resolve().parents[1]

def free_port():
    with closing(socket.socket()) as s:
        s.bind(('127.0.0.1',0))
        return s.getsockname()[1]

def make_request(url,payload=None):
    headers={'Authorization':'Basic '+base64.b64encode(b'smartspace:local-test-only').decode()}
    raw=None
    if payload is not None:
        raw=json.dumps(payload,ensure_ascii=False).encode('utf8')
        headers['Content-Type']='application/json'
    req=Request(url, data=raw, headers=headers, method='POST' if raw is not None else 'GET')
    with urlopen(req,timeout=30) as r:
        data=r.read()
        return json.loads(data) if 'json' in r.headers.get('content-type','') else data

def wait_ready(url,p1,p2):
    for i in range(65):
        if p1.poll() is not None or p2.poll() is not None:
            raise RuntimeError('SYH mock or Node gateway exited unexpectedly')
        try:
            make_request(url)
            return
        except (ConnectionError, URLError, TimeoutError):
            time.sleep(0.15)
    raise RuntimeError('Local gateway did not become ready')

def main():
    real=free_port();web=free_port()
    db_dir=tempfile.TemporaryDirectory(prefix='smarttoken-http-smoke-')
    env=dict(os.environ,SMARTTOKEN_RUN_DB=str(Path(db_dir.name)/'mock.sqlite3'),SMARTTOKEN_DEMO_DB=str(Path(db_dir.name)/'demo.sqlite3'),PYTHONPATH=str(ROOT),SMARTTOKEN_PLAN_ONLY='0',PORT=str(web),HOST='127.0.0.1',
             SMARTSPACE_ACCESS_PASSWORD='local-test-only',SMARTTOKEN_API_KEY='',
             SYH_ROUTES_SERVICE_URL=f'http://127.0.0.1:{real}/api/v1/routes',
             SYH_RUN_SERVICE_URL=f'http://127.0.0.1:{real}/api/v1/run',
             SYH_OFFLINE_SERVICE_BASE_URL=f'http://127.0.0.1:{real}',
             SMARTTOKEN_SYH_WEB_ROOT=str(ROOT/'syh/web'))
    p1=subprocess.Popen([sys.executable,'-m','syh.server','serve','--mock',
                         '--host','127.0.0.1','--port',str(real)],cwd=ROOT,env=env,
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    p2=subprocess.Popen(['node','llc/llm/server/index.js'],cwd=ROOT,env=env,
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        base=f'http://127.0.0.1:{web}'
        wait_ready(f'http://127.0.0.1:{real}/api/v1/offline/catalog',p1,p2)
        wait_ready(base+'/api/integration/status',p1,p2)
        status=make_request(base+'/api/integration/status')
        assert status['real_configured'] and status['demo_configured'] and status['mode']=='integrated'
        from syh.src.mocks import load
        task=load('01_'); task['request_id']='smoke-http-gateway-real'
        route=make_request(base+'/api/v1/routes',task)
        assert route['status']=='ready' and route['routes']
        run=make_request(base+'/api/v1/run',task)
        assert run['status']=='completed'
        view=make_request(base+'/api/v1/runs/smoke-http-gateway-real/view')
        assert view['status']=='completed' and view['mode']=='real_execution'
        demo=make_request(base+'/api/v1/demo/plan',{'prompt':'请计算100到120的增长率并解释','budget_usd':0.05,'minimum_quality':0.5})
        assert demo['data_mode']=='interactive_simulation' and demo['real_execution_available'] is False
        assert b'<!doctype html>' in make_request(base+'/real.html').lower()
        print(json.dumps(dict(ok=True,origin='mock-only',gateway='node',syh='mock RunService',
            preview=route['status'],run=run['status'],demo=demo['data_mode'],view=view['mode'])))
        return 0
    finally:
        for p in (p2,p1):p.terminate()
        for p in (p2,p1):
            try:p.wait(timeout=8)
            except subprocess.TimeoutExpired:p.kill();p.wait()
        db_dir.cleanup()
if __name__=='__main__':raise SystemExit(main())
