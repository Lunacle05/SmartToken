# LY Phase 6 Hardening Report

Date: 2026-11-05  
Branch: `codex/ly-production-ready-v1`  
Scope: service security, operations, error analysis, threshold calibration, and active-learning expansion

---

## 1. Completed hardening

### 1.1 Service authentication

The LY service now supports Bearer authentication:

```text
Authorization: Bearer <LY_API_KEY>
```

Behavior:

- `GET /health` remains available for health checks.
- `POST /task-plan` requires authentication when an API key is configured.
- `POST /plans` requires authentication when an API key is configured.
- Missing or invalid credentials return `401 UNAUTHORIZED`.

### 1.2 Rate limiting

The service now applies a per-IP sliding-window limiter.

Default:

```text
120 requests / 60 seconds
```

Exceeded requests return:

```text
429 RATE_LIMITED
```

### 1.3 Structured logs

The service now writes JSONL logs:

```text
ly/logs/service.jsonl
```

Each log row contains:

- timestamp
- request_id
- method
- path
- status
- client_ip
- latency_ms
- error_code

Prompt content is not logged.

---

## 2. Active-learning expansion

A second 250-row worklist was generated from the remaining active-learning pool.

| Item | Count |
|---|---:|
| Remaining pool rows | 2,612 |
| Newly selected rows | 250 |
| agents-focused rows | 150 |
| instruction-following-focused rows | 75 |
| high-entropy rows | 25 |

Files:

```text
ly/data/active_learning/active_learning_worklist_v2.csv
ly/data/active_learning/active_learning_worklist_v2_prefilled.csv
ly/data/active_learning/active_learning_worklist_v2_prefilled.xlsx
```

All 250 rows are pending human review.

---

## 3. Error analysis

A reproducible error-analysis script was added:

```text
ly/scripts/analyze_task_classifier_errors.py
```

Output:

```text
ly/experiments/error_analysis_v1/summary.json
ly/experiments/error_analysis_v1/all_errors.csv
```

Top error dimensions:

| Dimension | False positives | False negatives |
|---|---:|---:|
| instruction_following | 86 | 2 |
| reasoning | 57 | 1 |
| knowledge | 36 | 6 |

This confirms that `instruction_following` remains the highest-priority data and threshold target.

---

## 4. Threshold calibration

A reproducible threshold-calibration script was added:

```text
ly/scripts/calibrate_task_classifier_thresholds.py
```

Output:

```text
ly/experiments/threshold_calibration_v1.json
```

Result:

```text
All eight current thresholds are already optimal on the human-reviewed validation set.
```

No threshold changes were applied.

---

## 5. Documentation

Added:

- `docs/DEPLOYMENT.md`
- `docs/OPERATIONS.md`
- `docs/SECURITY.md`
- `docs/InputRefs_Content_Design.md`
- `docs/RELEASE_NOTES_v1.md`
- `docs/REPRODUCIBILITY.md`
- `ly/docs/Service_Runbook.md`

---

## 6. Verification

| Test | Result |
|---|---|
| LY unit tests | 33 / 33 passed |
| Service hardening integration test | Passed |
| LLC -> LY 5-case Mock | 5 / 5 passed |
| 30-case Task Decomposer regression | 30 / 30 passed |
| Internal 10-case chain | 10 / 10 passed |
| Unified internal 30-case regression | 30 / 30 passed |

Manual service hardening check:

```text
health  -> 200
no auth -> 401
auth    -> 200
rate    -> 429
```

---

## 7. Remaining items

- Review the 250-row active-learning v2 worklist.
- Add real user-traffic prompts.
- Add a real provider adapter.
- Configure production monitoring and alerting.
- Commit and tag `ly-v1.0.0`.
