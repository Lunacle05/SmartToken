"""Start the packaged stack on ephemeral loopback ports and test real forecasts."""
import argparse
import base64
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from run import prepare_runtime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--encoder-path', type=Path, default=ROOT / 'artifacts/encoder')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--skip-ocr', action='store_true', help='explicitly skip scanned PDF integration')
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('output exists; choose a new receipt path')
    environment = dict(os.environ)
    environment.update(SMARTTOKEN_LLC_ROOT=str(ROOT), SMARTTOKEN_PYTHON=sys.executable,
                       SMARTTOKEN_ENCODER_PATH=str(args.encoder_path.resolve()),
                       SMARTTOKEN_RECOMMENDATION_PORT=str(free_port()), PORT=str(free_port()),
                       SMARTSPACE_ACCESS_PASSWORD=secrets.token_urlsafe(24),
                       SMARTTOKEN_OCR_LANGUAGES=environment.get('SMARTTOKEN_OCR_LANGUAGES', 'eng+chi_sim'))
    config = prepare_runtime(ROOT, env_file=ROOT / 'config/smoke-absent.env', environ=environment)
    base = 'http://127.0.0.1:' + config['env']['PORT']
    auth = 'Basic ' + base64.b64encode(('smartspace:' + environment['SMARTSPACE_ACCESS_PASSWORD']).encode()).decode()

    def call(path, payload=None, authorized=True, timeout=115):
        headers = {'Content-Type': 'application/json'}
        if authorized:
            headers['Authorization'] = auth
        request = urllib.request.Request(base + path, headers=headers,
                    data=json.dumps(payload).encode() if payload is not None else None)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    processes = []
    with tempfile.TemporaryDirectory(prefix='smarttoken-smoke-') as directory:
        with (Path(directory) / 'stack.log').open('w+', encoding='utf-8') as log:
            try:
                for command in [config['api_command'], config['web_command']]:
                    processes.append(subprocess.Popen(command, cwd=ROOT, env=config['env'], stdout=log, stderr=log))
                deadline = time.monotonic() + 180
                while time.monotonic() < deadline:
                    if any(p.poll() is not None for p in processes):
                        raise RuntimeError('packaged stack exited before startup')
                    try:
                        with urllib.request.urlopen('http://127.0.0.1:' + config['env']['SMARTTOKEN_RECOMMENDATION_PORT'] +
                                                    '/api/v1/offline/catalog', timeout=2) as response:
                            if response.status == 200 and call('/', timeout=2)[0] == 200:
                                break
                    except (OSError, urllib.error.URLError):
                        pass
                    time.sleep(.2)
                else:
                    raise RuntimeError('packaged stack startup timed out')
                from syh.tests.test_materials import pdf, docx, xlsx
                attachment = lambda name, data: {'name': name, 'content_base64': base64.b64encode(data).decode()}
                cases = [
                    ('book', '写一个300字的白夜行读后感', []),
                    ('code', 'Write a Python function that returns the median of a list of integers.', []),
                    ('pdf', '帮我完成一下这个作业', [attachment('assignment.pdf', pdf())]),
                    ('csv', '总结这个表格', [attachment('revenue.csv', b'revenue\n100\n120\n')]),
                    ('docx', '帮我完成一下这个作业', [attachment('assignment.docx', docx())]),
                    ('xlsx', '分析这个表格', [attachment('data.xlsx', xlsx())]),
                ]
                if not args.skip_ocr:
                    from syh.tests.test_pdf_ocr import scanned_pdf
                    cases.append(('scanned_pdf', '帮我完成一下这个作业', [attachment('scan.pdf', scanned_pdf())]))
                results = []
                for name, prompt, files in cases:
                    request = dict(schema_version='1.0', request_id='release-' + name, original_prompt=prompt,
                                   constraints=dict(budget_usd=.05, quality_priority='balanced', max_subtasks=4, allow_split=True),
                                   generation=dict(temperature=0, max_output_tokens=32768), attachments=files)
                    status, content = call('/api/v1/recommendations', request)
                    result = json.loads(content)
                    if status != 200 or len(result.get('forecast', {}).get('rows', [])) != 5:
                        raise AssertionError('forecast failed for ' + name + ': HTTP ' + str(status))
                    assert result['execution_performed'] is False and result['actual_total_tokens'] is None
                    assert result['forecast']['quality_guaranteed'] is False
                    if files:
                        assert result['materials']['extracted_text_chars'] > 0
                    results.append(dict(case=name, http=status, status=result['status'],
                                        totals=[r['estimated_total_tokens'] for r in result['forecast']['rows']],
                                        material_chars=result['materials']['extracted_text_chars']))
                assert call('/', authorized=False)[0] == 401
                assert b'data-page="recommendations"' in call('/')[1]
                for path in ['/api/chat', '/api/v1/run', '/api/executions', '/api/reports/generate']:
                    assert call(path, {})[0] == 405
                invalid = dict(request, attachments=[attachment('bad.pdf', b'not a PDF')])
                assert call('/api/v1/recommendations', invalid)[0] == 422
                report = dict(verified=True, layout='llc-only', cases=results, ocr_tested=not args.skip_ocr,
                              unauthenticated_http=401, disabled_execution_http=405, corrupt_pdf_http=422,
                              final_task_executions=0, new_task_actual_tokens=None)
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
                print(json.dumps(report, ensure_ascii=False, indent=2))
            except Exception:
                log.flush()
                log.seek(0)
                # The launcher does not put the random password into its argv or log.
                print(log.read()[-6000:], file=sys.stderr)
                raise
            finally:
                for process in reversed(processes):
                    if process.poll() is None:
                        process.terminate()
                for process in processes:
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()


if __name__ == '__main__':
    main()
