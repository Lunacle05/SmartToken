"""Explicit Mock entrypoint. Never silently fallback to mock in production."""
from pathlib import Path
from optimization.app.api import create_app
from optimization.src.mocks import mock_service
from optimization.src.run_store import SQLiteRunStore

log_dir = Path(__file__).resolve().parents[1] / 'logs'
service = mock_service(log_dir / 'mock_runs.jsonl')
service.run_store = SQLiteRunStore(log_dir / 'mock_runs.sqlite3')
app = create_app(service)
