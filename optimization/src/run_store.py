"""Request-id deduplication and a durable local execution journal.

An interrupted claim stays active: restarting never silently repeats billed work.
Only one computer/local SQLite file is supported; this is not distributed locking.
"""
from contextlib import closing
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
from threading import RLock
from optimization.src.contracts import ContractError


def fingerprint(request):
    return hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def check_existing(row, digest):
    if row['fingerprint'] != digest:
        raise ContractError('request_id already belongs to a different request', 'REQUEST_ID_CONFLICT')
    if row['state'] != 'finished':
        raise ContractError('Request is running or interrupted; inspect its journal before any new execution', 'RUN_IN_PROGRESS')
    return deepcopy(row['result'])


class MemoryRunStore:
    def __init__(self):
        self.rows, self.lock = {}, RLock()

    def claim(self, request):
        rid, digest = request['request_id'], fingerprint(request)
        with self.lock:
            if rid in self.rows:
                return check_existing(self.rows[rid], digest)
            self.rows[rid] = dict(fingerprint=digest, state='running', result=None, events=[])

    def append(self, request_id, event):
        with self.lock:
            self.rows[request_id]['events'].append(deepcopy(event))

    def finish(self, request_id, result):
        with self.lock:
            self.rows[request_id].update(state='finished', result=deepcopy(result))

    def inspect(self, request_id):
        with self.lock:
            return deepcopy(self.rows.get(request_id))


class SQLiteRunStore:
    def __init__(self, path):
        self.path = str(Path(path).resolve())
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS runs (request_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, state TEXT NOT NULL, result TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT NOT NULL, payload TEXT NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS events_request ON events(request_id, seq)')

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def claim(self, request):
        rid, digest = request['request_id'], fingerprint(request)
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT fingerprint,state,result FROM runs WHERE request_id=?', (rid,)).fetchone()
            if row:
                return check_existing(dict(fingerprint=row[0], state=row[1], result=json.loads(row[2]) if row[2] else None), digest)
            db.execute('INSERT INTO runs VALUES (?, ?, ?, NULL)', (rid, digest, 'running'))

    def append(self, request_id, event):
        payload = json.dumps(event, ensure_ascii=False, allow_nan=False)
        with closing(self.connect()) as db, db:
            db.execute('INSERT INTO events(request_id,payload) VALUES (?,?)', (request_id, payload))

    def finish(self, request_id, result):
        payload = json.dumps(result, ensure_ascii=False, allow_nan=False)
        with closing(self.connect()) as db, db:
            cursor = db.execute('UPDATE runs SET state=?,result=? WHERE request_id=? AND state=?', ('finished', payload, request_id, 'running'))
            if cursor.rowcount != 1:
                raise RuntimeError('Missing active request claim')

    def inspect(self, request_id):
        with closing(self.connect()) as db:
            row = db.execute('SELECT fingerprint,state,result FROM runs WHERE request_id=?', (request_id,)).fetchone()
            if row is None:
                return None
            events = [json.loads(r[0]) for r in db.execute('SELECT payload FROM events WHERE request_id=? ORDER BY seq', (request_id,))]
            return dict(fingerprint=row[0], state=row[1], result=json.loads(row[2]) if row[2] else None, events=events)
