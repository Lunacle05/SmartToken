"""Collect service metrics from the LY JSONL request log."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any, Dict


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = math.ceil(percentile * len(ordered)) - 1
    return ordered[max(0, min(index, len(ordered)-1))]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log-path", default="ly/logs/service.jsonl")
    parser.add_argument("--out", default="ly/logs/metrics.json")
    args = parser.parse_args()

    log_path = Path(args.log_path)
    if not log_path.exists():
        raise FileNotFoundError(f"service log not found: {log_path}")

    records = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    latencies = [float(row["latency_ms"]) for row in records if row.get("latency_ms") is not None]
    statuses = Counter(int(row["status"]) for row in records)
    errors = Counter(row.get("error_code") for row in records if row.get("error_code"))
    methods = Counter(row.get("method") for row in records)
    paths = Counter(row.get("path") for row in records)

    metrics: Dict[str, Any] = {
        "total_requests": len(records),
        "status_counts": dict(statuses),
        "error_counts": dict(errors),
        "method_counts": dict(methods),
        "path_counts": dict(paths),
        "latency": {
            "count": len(latencies),
            "mean_ms": sum(latencies)/len(latencies) if latencies else None,
            "p50_ms": _percentile(latencies, .50),
            "p90_ms": _percentile(latencies, .90),
            "p95_ms": _percentile(latencies, .95),
            "p99_ms": _percentile(latencies, .99),
        },
        "alert_rules": {
            "error_rate_gt": 0.05,
            "p95_latency_ms_gt": 5000,
            "status_5xx_gt": 0,
        },
    }

    total = len(records)
    error_count = sum(count for status, count in statuses.items() if status >= 400)
    metrics["alerts"] = {
        "error_rate_exceeded": bool(total and error_count/total > .05),
        "p95_latency_exceeded": bool(
            metrics["latency"]["p95_ms"] is not None
            and metrics["latency"]["p95_ms"] > 5000
        ),
        "server_error_present": bool(statuses.get(500, 0) + statuses.get(502, 0) > 0),
    }

    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
