"""Run all maintained Python tests from the application root."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
for command in [
    [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-t', '.', '-v'],
    [sys.executable, '-m', 'unittest', 'discover', '-s', 'ml/tests', '-t', '.', '-v'],
    [sys.executable, '-m', 'unittest', 'discover', '-s', 'dl/tests', '-t', '.', '-v'],
    [sys.executable, '-m', 'unittest', 'discover', '-s', 'syh/tests', '-t', '.', '-v'],
]:
    completed = subprocess.run(command, cwd=root)
    if completed.returncode:
        raise SystemExit(completed.returncode)
