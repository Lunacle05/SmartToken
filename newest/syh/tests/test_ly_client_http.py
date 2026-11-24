"""Real local HTTP boundary exercise; mock model server, no large model required."""
from contextlib import contextmanager
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import json
import pytest
from syh.src.ly_client import LYPlannerClient
from syh.src.contracts import ContractError
from syh.tests.test_four_team_integrated import run_request, task
from ly.src.task_decomposer.schema import DIMENSIONS


@contextmanager
def fake_ly(*, backend='best_per_dimension', key='example-local-secret', bad_plan=False):
    observed=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def respond(self,status,payload):
            data=json.dumps(payload,ensure_ascii=False).encode('utf-8')
            self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)))
            self.end_headers();self.wfile.write(data)
        def do_GET(self):
            if self.path != '/health':return self.respond(404,{})
            self.respond(200,{'status':'ok','backend':backend,'splitter':'ml',
                'classifier_model_loaded':True,'splitter_model_loaded':True,
                'dimension_head_mapping':{d:{'selected_backend':'best8'} for d in DIMENSIONS}})
        def do_POST(self):
            observed.append({'path':self.path,'auth':self.headers.get('Authorization')})
            if self.headers.get('Authorization')!='Bearer '+key:return self.respond(401,{'error':'UNAUTHORIZED'})
            if self.path!='/task-plan':return self.respond(404,{})
            request=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
            payload={'schema_version':'1.0','request_id':request['request_id'],
                     'subtasks':[],'direct_task':task('DIRECT',request['original_prompt'],[])}
            if bad_plan:payload['request_id']='different-id'
            self.respond(200,payload)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield 'http://127.0.0.1:'+str(server.server_port)+'/task-plan',observed
    finally:server.shutdown();thread.join();server.server_close()


def test_http_planner_is_only_real_source_and_empty_direct():
    with fake_ly() as (url,observed):
        client=LYPlannerClient(url,'example-local-secret',timeout=5)
        request=run_request()
        plan=client.analyze(request)
        assert plan['direct_task']['dimensions']==[]
        assert plan['request_id']==request['request_id']
        assert len(observed)==1 and observed[0]['path']=='/task-plan'
        assert observed[0]['auth']=='Bearer example-local-secret'
        assert client.last_health['backend']=='best_per_dimension'


def test_http_planner_backend_mismatch_fails_before_plan():
    with fake_ly(backend='v5') as (url,observed):
        with pytest.raises(ContractError,match='verified eight-head') as exc:
            LYPlannerClient(url,'example-local-secret').analyze(run_request())
        assert exc.value.code=='LY_BACKEND_MISMATCH'
        assert observed==[]


def test_http_planner_wrong_key_and_identity_fails_closed():
    with fake_ly(bad_plan=True) as (url,observed):
        with pytest.raises(ContractError) as exc:
            LYPlannerClient(url,'example-local-secret').analyze(run_request())
        assert exc.value.code=='INVALID_DAG'
    with fake_ly() as (url,observed):
        with pytest.raises(ContractError) as exc:
            LYPlannerClient(url,'wrong-key').analyze(run_request())
        assert exc.value.code=='LY_AUTH_FAILED'


def test_planner_forbids_external_network_ssrf_and_missing_key():
    for url in ('https://api.example.com/task-plan', 'http://example.com/task-plan',
                'http://localhost:8101/other', 'http://localhost:8101/task-plan?admin=1'):
        with pytest.raises(ContractError) as exc:LYPlannerClient(url,'key')
        assert exc.value.code=='LY_NOT_CONFIGURED'
    with pytest.raises(ContractError):LYPlannerClient('http://127.0.0.1:8101/task-plan','')
