"""Start, inspect and stop only this submission's Linux/WSL service processes."""
from pathlib import Path
import argparse
import base64
import hashlib
import json
import os
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / 'outputs/services.json'
ACCESS = ROOT / 'outputs/local-access.json'


def asset_path(root, relative):
    root = Path(root).resolve()
    path = Path(relative)
    if path.is_absolute():
        raise ValueError('Configuration asset paths must be relative to the submission')
    path = (root / path).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Configuration asset path escapes the submission')
    return path


def validate_ports(ports):
    required = {'machine_learning', 'reference_data', 'planning', 'web'}
    if set(ports) != required or any(type(p) is not int or not 1 <= p <= 65535 for p in ports.values()):
        raise ValueError('Configure four valid integer service ports')
    if len(set(ports.values())) != len(ports):
        raise ValueError('Service ports must be distinct')
    return ports


def load_config():
    config = json.loads((ROOT / 'config/runtime.json').read_text(encoding='utf-8'))
    validate_ports(config['ports'])
    for value in config['assets'].values():
        asset_path(ROOT, value)
    return config


def service_commands(root, config, python, node):
    ports = validate_ports(config['ports'])
    learned = asset_path(root, config['assets']['learned'])
    digest = config.get('sha256', {}).get('learned', '')
    if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
        raise ValueError('Learned splitter needs its immutable SHA256 in config/runtime.json')
    return {
        'machine_learning': [python, str(Path(root) / 'machine_learning/scripts/serve.py'),
              '--backend', 'best_per_dimension', '--allow-research-backend', '--acknowledge-research',
              '--splitter', 'learned', '--learned-decomposition-model', str(learned),
              '--learned-decomposition-sha256', digest, '--host', '127.0.0.1', '--port', str(ports['machine_learning']),
              '--log-path', str(Path(root) / 'outputs/machine-learning.jsonl')],
        'reference_data': [python, '-m', 'uvicorn', 'optimization.app.api:app', '--host', '127.0.0.1', '--port', str(ports['reference_data'])],
        'planning': [python, '-m', 'optimization.server', 'serve', '--host', '127.0.0.1', '--port', str(ports['planning'])],
        'web': [node, str(Path(root) / 'server/index.js')],
    }


def child_environment(root, config, python, credentials, inherited=None):
    inherited = os.environ if inherited is None else inherited
    prefixes = ('SMARTTOKEN_', 'SMARTSPACE_', 'SYH_', 'ML_', 'LLM_', 'HF_', 'HUGGINGFACE_', 'TRANSFORMERS_')
    env = {key: value for key, value in inherited.items()
           if not key.startswith(prefixes) and key not in ('PYTHONPATH', 'PYTHONHOME', 'PORT', 'HOST')}
    root = Path(root).resolve()
    ports, assets = config['ports'], config['assets']
    resolved = {name: str(asset_path(root, value)) for name, value in assets.items()}
    env.update({
        'PYTHONNOUSERSITE': '1', 'PYTHONDONTWRITEBYTECODE': '1',
        'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1',
        'HF_HOME': str(root / 'outputs/huggingface-cache'),
        'SMARTTOKEN_PYTHON': python,
        'SMARTTOKEN_WORKFLOW_MODE': 'plan_only', 'SMARTTOKEN_PLAN_ONLY': '0',
        'SMARTTOKEN_API_KEY': credentials['api_key'], 'SMARTTOKEN_LY_API_KEY': credentials['api_key'],
        'SMARTSPACE_ACCESS_PASSWORD': credentials['password'],
        'SMARTTOKEN_SERVICE_FACTORY': 'optimization.submission_factory:create_service',
        'SMARTTOKEN_LY_TASKPLAN_URL': f"http://127.0.0.1:{ports['machine_learning']}/task-plan",
        'SMARTTOKEN_ENCODER_PATH': resolved['encoder'], 'SMARTTOKEN_QWEN_TOKENIZER': resolved['tokenizer'],
        'SMARTTOKEN_PREDICTOR_DIR': resolved['predictor'],
        'SMARTTOKEN_HISTORICAL_REGISTRY': resolved['registry'],
        'SMARTTOKEN_HISTORICAL_REGISTRY_SHA256': config['sha256']['registry'],
        'SMARTTOKEN_HISTORICAL_CATALOG': resolved['catalog'],
        'SMARTTOKEN_PLANNING_SCORE_EVIDENCE': resolved['evidence'],
        'SMARTTOKEN_OCR_LANGUAGES': config.get('ocr_languages', 'chi_sim+eng'),
        'SMARTTOKEN_RUN_DB': str(root / 'outputs/planning.sqlite3'),
        'SMARTTOKEN_DEMO_DB': str(root / 'outputs/demo.sqlite3'),
        'SMARTTOKEN_SEMANTIC_PLANNER': '1' if config.get('semantic_planner', {}).get('enabled', False) else '0',
        'SMARTTOKEN_OLLAMA_URL': config.get('semantic_planner', {}).get('endpoint', 'http://127.0.0.1:11434'),
        'SMARTTOKEN_PLANNER_MODEL': config.get('semantic_planner', {}).get('model', 'qwen3:8b'),
        'SMARTTOKEN_PLANNER_CACHE': str(root / 'outputs/semantic-plans.sqlite3'),
        'SMARTTOKEN_PLANNER_TIMEOUT': '100',
        'SMARTSPACE_RECORD_DIR': str(root / 'outputs/task-records'),
        'SMARTTOKEN_SYH_WEB_ROOT': str(root / 'optimization/web'),
        'ML_PLAN_SERVICE_URL': f"http://127.0.0.1:{ports['machine_learning']}/plans",
        'ML_SERVICE_API_KEY': credentials['api_key'],
        'SYH_ROUTES_SERVICE_URL': f"http://127.0.0.1:{ports['planning']}/api/v1/routes",
        'SYH_RUN_SERVICE_URL': f"http://127.0.0.1:{ports['planning']}/api/v1/run",
        'SYH_OFFLINE_SERVICE_BASE_URL': f"http://127.0.0.1:{ports['reference_data']}",
        'HOST': '127.0.0.1', 'PORT': str(ports['web']),
    })
    return env


def credentials():
    if ACCESS.exists():
        return json.loads(ACCESS.read_text(encoding='utf-8'))
    ACCESS.parent.mkdir(parents=True, exist_ok=True)
    value = {'username': 'smartspace', 'password': secrets.token_urlsafe(18), 'api_key': secrets.token_urlsafe(32)}
    descriptor = os.open(ACCESS, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
        json.dump(value, stream)
    return value


def proc_identity(pid):
    proc = Path('/proc') / str(pid)
    try:
        fields = (proc / 'stat').read_text().rsplit(')', 1)[1].split()
        return {'cwd': str((proc / 'cwd').resolve()), 'start_ticks': fields[19]}
    except (FileNotFoundError, ProcessLookupError, PermissionError, IndexError):
        return None


def owned(row):
    current = proc_identity(row['pid'])
    return bool(current and current['cwd'] == str(ROOT) and current['start_ticks'] == row['start_ticks'])


def listening(port):
    with socket.socket() as connection:
        connection.settimeout(0.2)
        return connection.connect_ex(('127.0.0.1', port)) == 0


def rows():
    return json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {}


def status(config):
    records = rows()
    return {name: {'port': port, 'pid': records.get(name, {}).get('pid'),
                   'owned': name in records and owned(records[name]), 'listening': listening(port)}
            for name, port in config['ports'].items()}


def stop():
    records = rows()
    for row in records.values():
        if owned(row):
            os.kill(row['pid'], signal.SIGTERM)
    deadline = time.monotonic() + 20
    while any(owned(row) for row in records.values()) and time.monotonic() < deadline:
        time.sleep(0.2)
    if any(owned(row) for row in records.values()):
        raise RuntimeError('A submission process remains running; inspect outputs/service-*.log')


def readiness(config, access):
    ports = config['ports']
    auth = 'Basic ' + base64.b64encode(('smartspace:' + access['password']).encode()).decode()
    targets = {'machine_learning': f"http://127.0.0.1:{ports['machine_learning']}/health",
               'reference_data': f"http://127.0.0.1:{ports['reference_data']}/openapi.json",
               'planning': f"http://127.0.0.1:{ports['planning']}/openapi.json",
               'web': f"http://127.0.0.1:{ports['web']}/api/integration/status"}
    result = {}
    for name, url in targets.items():
        try:
            with urlopen(Request(url, headers={'Authorization': auth} if name == 'web' else {}), timeout=2) as response:
                document = json.load(response)
            valid = (name not in ('machine_learning', 'web') or
                     name == 'machine_learning' and document.get('backend') == 'best_per_dimension'
                     and document.get('splitter_backend') == 'learned_decomposition_v1'
                     and document.get('classifier_model_loaded') is True
                     or name == 'web' and document.get('workflow_mode') == 'plan_only')
            result[name] = bool(valid)
        except (OSError, ValueError):
            result[name] = False
    return result


def start(config, node, timeout):
    if sys.platform != 'linux':
        raise RuntimeError('Start this submission in Linux or WSL with Python 3.12')
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError('The pretrained artifacts are validated with Python 3.12')
    records = rows()
    if any(owned(row) for row in records.values()):
        raise RuntimeError('Recorded services still run; use status or stop first')
    if any(listening(port) for port in config['ports'].values()):
        raise RuntimeError('A configured port is occupied; choose unused ports in config/runtime.json')
    subprocess.run([sys.executable, str(ROOT / 'scripts/check_environment.py'), '--assets-only'], cwd=ROOT, check=True)
    access = credentials()
    environment = child_environment(ROOT, config, sys.executable, access)
    commands = service_commands(ROOT, config, sys.executable, node)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    records = {}
    try:
        for name, command in commands.items():
            with (STATE.parent / ('service-' + name + '.log')).open('ab') as stream:
                process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=stream,
                                           stderr=subprocess.STDOUT, start_new_session=True)
            identity = proc_identity(process.pid)
            if identity is None:
                raise RuntimeError(name + ' exited before startup registration')
            records[name] = {'pid': process.pid, **identity}
            STATE.write_text(json.dumps(records, indent=2), encoding='utf-8')
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if any(not owned(row) for row in records.values()):
                raise RuntimeError('A submission service exited; inspect outputs/service-*.log')
            if all(readiness(config, access).values()):
                return
            time.sleep(1)
        raise RuntimeError('Submission startup timed out; inspect outputs/service-*.log')
    except BaseException:
        stop()
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('start', 'status', 'stop', 'access', 'check'))
    parser.add_argument('--node', default='node')
    parser.add_argument('--timeout', type=int, default=600)
    args = parser.parse_args(argv)
    try:
        if args.action == 'stop':
            stop()
            print(json.dumps({'stopped': True}))
            return 0
        config = load_config()
        if args.action == 'check':
            return subprocess.run([sys.executable, str(ROOT / 'scripts/check_environment.py')], cwd=ROOT).returncode
        if args.action == 'access':
            if not ACCESS.exists():
                raise RuntimeError('Start the submission before requesting local browser access')
            access = credentials()
            print(json.dumps({'url': f"http://127.0.0.1:{config['ports']['web']}",
                              'username': access['username'], 'password': access['password']}, indent=2))
            return 0
        if args.action == 'start':
            node = shutil.which(args.node)
            if not node:
                raise RuntimeError('Node.js is unavailable; install the recorded Node runtime or use --node')
            start(config, node, args.timeout)
        print(json.dumps(status(config), indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(json.dumps({'passed': False, 'message': str(exc)}), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
