"""Evaluate service metrics and fail when an alert threshold is exceeded."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--metrics", default="ly/logs/metrics.json")
    parser.add_argument("--output", default="ly/logs/alerts.json")
    args = parser.parse_args()

    metrics = json.loads(Path(args.metrics).read_text(encoding="utf-8"))
    alerts = metrics.get("alerts", {})
    Path(args.output).write_text(
        json.dumps(alerts, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(alerts, ensure_ascii=False, indent=2))
    if any(alerts.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
