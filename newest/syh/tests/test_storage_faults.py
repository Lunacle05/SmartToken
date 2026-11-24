"""Storage fault injection; no network, provider calls, or actual disk filling."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from unittest.mock import patch
import unittest
from syh.src.mocks import load, mock_service
from syh.src.run_store import SQLiteRunStore


class StorageFaultTests(unittest.TestCase):
    def test_transient_event_write_failure_never_finishes_or_replays(self):
        for kind, occurrence, expected_calls in [('catalog_snapshot', 1, 0), ('decision', 1, 0),
                ('call_started', 1, 0), ('execution', 1, 1), ('call_started', 2, 1),
                ('execution', 2, 2), ('result', 1, 2)]:
            with self.subTest(kind=kind, occurrence=occurrence), tempfile.TemporaryDirectory() as tmp:
                store = SQLiteRunStore(Path(tmp)/'runs.db')
                service = mock_service(); service.run_store = store
                append, seen = store.append, 0
                def intermittent_failure(rid, event):
                    nonlocal seen
                    if event['kind'] == kind:
                        seen += 1
                        if seen == occurrence:
                            raise OSError('synthetic write failure')
                    return append(rid, event)
                with patch.object(store, 'append', intermittent_failure):
                    with self.assertRaises(OSError): service.run(load('01_'))
                self.assertEqual(len(service.adapter.calls), expected_calls)
                saved = store.inspect('demo-001')
                self.assertEqual(saved['state'], 'running')
                self.assertIsNone(saved['result'])
                restart = mock_service(); restart.run_store = SQLiteRunStore(store.path)
                self.assertEqual(restart.run(load('01_'))['error']['code'], 'RUN_IN_PROGRESS')
                self.assertEqual(restart.adapter.calls, [])

    def test_real_sqlite_lock_after_call_cannot_be_misclassified_as_finished(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteRunStore(Path(tmp)/'runs.db')
            service = mock_service(); service.run_store = store
            append = store.append
            def locked_receipt(rid, event):
                if event['kind'] != 'execution': return append(rid, event)
                with closing(sqlite3.connect(store.path)) as blocker:
                    blocker.execute('BEGIN IMMEDIATE')
                    try:
                        return append(rid, event)
                    finally:
                        blocker.rollback()
            with patch.object(store, 'connect', lambda: sqlite3.connect(store.path, timeout=.01)), patch.object(store, 'append', locked_receipt):
                with self.assertRaises(sqlite3.OperationalError): service.run(load('01_'))
            self.assertEqual(len(service.adapter.calls), 1)
            row = store.inspect('demo-001')
            self.assertEqual(row['state'], 'running')
            self.assertEqual(row['events'][-1]['kind'], 'call_started')
            self.assertFalse(any(e['kind'] == 'result' for e in row['events']))
            self.assertEqual(service.run(load('01_'))['error']['code'], 'RUN_IN_PROGRESS')

    def test_lock_before_claim_has_no_call_and_leaves_no_false_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteRunStore(Path(tmp)/'runs.db')
            service = mock_service(); service.run_store = store
            with closing(sqlite3.connect(store.path)) as blocker:
                blocker.execute('BEGIN IMMEDIATE')
                try:
                    with patch.object(store, 'connect', lambda: sqlite3.connect(store.path, timeout=.01)):
                        with self.assertRaises(sqlite3.OperationalError): service.run(load('01_'))
                finally:
                    blocker.rollback()
            self.assertEqual(service.adapter.calls, [])
            self.assertIsNone(store.inspect('demo-001'))
            self.assertEqual(service.run(load('01_'))['status'], 'completed')

    def test_jsonl_export_failure_preserves_sqlite_receipt_and_blocks_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = mock_service(); service.run_store = SQLiteRunStore(Path(tmp)/'runs.db')
            def fail_export(event):
                if event['kind'] == 'execution': raise OSError('synthetic JSONL failure')
            service.audit = fail_export
            with self.assertRaises(OSError): service.run(load('01_'))
            row = service.run_store.inspect('demo-001')
            self.assertEqual(row['state'], 'running')
            self.assertAlmostEqual(row['events'][-1]['actual_cost_usd'], .000555)
            self.assertEqual(len(service.adapter.calls), 1)
            self.assertEqual(service.run(load('01_'))['error']['code'], 'RUN_IN_PROGRESS')

    def test_lost_ack_after_final_commit_reuses_durable_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = mock_service(); service.run_store = SQLiteRunStore(Path(tmp)/'runs.db')
            finish = service.run_store.finish
            def commit_then_lose_ack(rid, result):
                finish(rid, result)
                raise OSError('synthetic lost acknowledgement after commit')
            with patch.object(service.run_store, 'finish', commit_then_lose_ack):
                with self.assertRaises(OSError): service.run(load('01_'))
            saved = service.run_store.inspect('demo-001')
            self.assertEqual(saved['state'], 'finished')
            restart = mock_service(); restart.run_store = SQLiteRunStore(service.run_store.path)
            self.assertEqual(restart.run(load('01_')), saved['result'])
            self.assertEqual(restart.adapter.calls, [])


if __name__ == '__main__': unittest.main()
