"""Explicit Mock entrypoint. Never silently fallback to mock in production."""
from pathlib import Path
from syh.app.api import create_app
from syh.src.mocks import mock_service

app = create_app(mock_service(Path(__file__).resolve().parents[1] / 'logs/mock_runs.jsonl'))
