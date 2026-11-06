# LY Priority Execution Report · 2026-11-06

## 1. Completed in this round

### 1.1 Active Learning v2 merged and retrained

The 250 reviewed active-learning v2 rows were merged into the training pool.

| Item | Count |
|---|---:|
| Previous train rows | 10,715 |
| Added v2 gold rows | 250 |
| New train rows | 10,965 |
| Valid rows | 2,548 |
| Test rows | 2,450 |

Three model experiments were run:

1. Full retrain
2. Targeted agents + instruction_following update
3. Targeted instruction_following-only update

The best model was:

```text
ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/model_bundle.joblib
```

Reason:

- Best overall micro-F1
- Best overall macro-F1
- Preserves the stronger agents estimator
- Substantially improves instruction_following

Final metrics:

| Metric | Value |
|---|---:|
| Micro-F1 | 0.8426 |
| Macro-F1 | 0.8203 |
| agents F1 | 0.6667 |
| instruction_following F1 | 0.6851 |

### 1.2 RealCatalog integrated into internal 10 / 30

`RealCatalog` is now attached to the internal 10-case and 30-case chains.

For each case, the runner writes:

```text
08_real_catalog_candidate_matrix.json
09_real_catalog_quality_report.json
```

Boundary:

- RealCatalog is used for audit.
- Execution still uses the mock catalog.
- Reason: all 7 real models are `callable=false`.

### 1.3 LLC missing interfaces reserved

New file:

```text
integration/llc_interfaces.py
```

Reserved interfaces:

1. `get_user_traffic_source()`
2. `get_real_token_predictor()`
3. `get_real_provider_adapter()`

These interfaces fail closed and do not return mock data.

### 1.4 LLC missing deliverables documented

New report:

```text
docs/LY_Part2_LLC_Missing_Deliverables.md
```

It records the missing LLC deliverables and required field contracts.

### 1.5 Monitoring and alerting

Added:

```text
ly/scripts/collect_service_metrics.py
```

Metrics collected:

- request count
- status counts
- error counts
- method/path counts
- mean latency
- p50 / p90 / p95 / p99 latency

Alert thresholds:

| Rule | Threshold |
|---|---:|
| Error rate | > 5% |
| p95 latency | > 5000 ms |
| 5xx responses | > 0 |

## 2. Verification

| Test | Result |
|---|---|
| LY unit tests | 33 / 33 |
| 30-case Task Decomposer regression | 30 / 30 |
| 5-case LLC -> LY Mock | 5 / 5 |
| Internal 10-case chain | 10 / 10 |
| Unified internal 30-case regression | 30 / 30 |
| RealCatalog audit integration | PASS |
| Service metrics collection | PASS |

## 3. Still blocked by LLC

1. Real user traffic logs
2. Real Token Predictor
3. Real Provider Adapter
4. Real model pool
5. Real provider usage
6. Real session/context fields
7. Real material references

## 4. Version freeze status

The code and artifacts are ready for an internal release candidate.

A final production tag is intentionally not created until the LLC deliverables above are provided.
