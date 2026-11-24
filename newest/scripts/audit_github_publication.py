#!/usr/bin/env python3
"""Conservative pre-push audit of the Git *index*, not all local files.

This helps catch common accidental commits. It is NOT a secret-scanning
service, a privacy review, or a license clearance. Do manual inspection too.
Usage from repo root: py -3.12 scripts/audit_github_publication.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import PurePosixPath

BLOCKED_NAMES = {
    '.env', 'credentials.json', 'secrets.json', 'id_rsa', 'id_ed25519',
}
BLOCKED_SUFFIXES = (
    '.pem', '.key', '.pfx', '.p12', '.sqlite', '.sqlite3', '.db',
    '.safetensors', '.pt', '.pth', '.onnx', '.gguf', '.ckpt',
    '.joblib', '.pkl', '.bin', '.zip', '.7z', '.tar', '.tar.gz',
)
BLOCKED_PREFIXES = (
    '.venv/', 'venv/', 'node_modules/',
    'syh/logs/', 'llc/frontend/.smartspace-data/',
    'llc/artifacts/encoder/', 'llc/artifacts/qwen-tokenizer/',
    'llc/artifacts/token_predictor/', 'ly/data/models/',
    'yjr/data/catalog/research-audit/',
    'dist/',
)
MAX_SCAN_BYTES = 3 * 1024 * 1024
LARGE_WARNING_BYTES = 5 * 1024 * 1024
SECRET_MARKERS = (
    ('private key block', re.compile(rb'-----BEGIN (?:RSA |OPENSSH |EC |ENCRYPTED )?PRIVATE KEY-----')),
    ('GitHub token', re.compile(rb'\b(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})')),
    ('OpenAI-style API token', re.compile(rb'\bsk-(?:proj-)?[A-Za-z0-9_-]{30,}')),
    ('AWS access key ID', re.compile(rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b')),
    ('hardcoded 32-hex API key', re.compile(rb'(?:SMARTTOKEN_API_KEY|SMARTTOKEN_LY_API_KEY|LLM_API_KEY|--api-key)\s*(?:=|:|\s)\s*[\x22\x27]?[0-9a-fA-F]{32,}')),
    ('printed local access password', re.compile(rb'Local access password:\s*[A-Za-z0-9_-]{24,}')),
)


def git(*args: str) -> bytes:
    proc = subprocess.run(['git', *args], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, check=False)
    if proc.returncode:
        raise RuntimeError(f'Git command failed (exit {proc.returncode}): git {" ".join(args)}')
    return proc.stdout


def blocked_path(path: str) -> str | None:
    p = PurePosixPath(path)
    lower = path.lower()
    filename = p.name.lower()
    if lower.startswith(BLOCKED_PREFIXES):
        return 'local runtime/private model path'
    if any(part.lower() in ('.venv', '__pycache__', 'node_modules') for part in p.parts):
        return 'generated dependency/cache directory'
    if filename in BLOCKED_NAMES or (filename.startswith('.env.') and filename != '.env.example'):
        return 'credential/config file'
    if filename.endswith(BLOCKED_SUFFIXES):
        return 'runtime model, archive, database or key file'
    if '.bak_' in filename or filename.endswith('.log'):
        return 'local backup/log'
    return None


def main() -> int:
    try:
        staged = [raw.decode('utf-8', errors='replace')
                  for raw in git('ls-files', '--cached', '-z').split(b'\0') if raw]
    except (RuntimeError, OSError) as exc:
        print('FAIL: not in a Git repository, or Git unavailable:', exc)
        return 2
    if not staged:
        print('FAIL: no staged files found; run git add selectively first.')
        return 2

    errors, warnings = [], []
    for path in staged:
        risk = blocked_path(path)
        if risk:
            errors.append((path, risk))
            continue
        try:
            data = git('show', ':' + path)
        except RuntimeError:
            warnings.append((path, 'cannot inspect staged content; review manually'))
            continue
        if len(data) > LARGE_WARNING_BYTES:
            warnings.append((path, f'large tracked file ({len(data):,} bytes); review data/license'))
        if len(data) > MAX_SCAN_BYTES or b'\x00' in data[:4096]:
            continue
        if path.lower() == '.env.example':
            continue
        for reason, pattern in SECRET_MARKERS:
            if pattern.search(data):
                errors.append((path, reason))
                break
    print(f'GitHub publication preflight: {len(staged)} staged files inspected')
    if errors:
        print('BLOCKED:')
        for path, reason in errors:
            print(f'  - {path}: {reason}')
    if warnings:
        print('REVIEW WARNINGS:')
        for path, reason in warnings:
            print(f'  - {path}: {reason}')
    if errors:
        print('FAIL: unstage and remove sensitive files before committing. Never print token values.')
        return 1
    print('PASS: no obvious blocked paths or high-confidence tokens in scanned staged text.')
    print('Still manually review datasets, screenshots, source licenses, and git diff --cached.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
