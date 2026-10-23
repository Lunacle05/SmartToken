"""Explicit Mock entrypoint. Never silently fallback to mock in production."""
from pathlib import Path
from syh.app.api import create_app
from syh.src.mocks import mock_service
from syh.src.run_store import SQLiteRunStore

log_dir = Path(__file__).resolve().parents[1] / 'logs'
service = mock_service(log_dir / 'mock_runs.jsonl')
service.run_store = SQLiteRunStore(log_dir / 'mock_runs.sqlite3')
app = create_app(service)
