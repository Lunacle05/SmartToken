# Cross-Team Modified Files v1.0.0

Date: 2026-11-06  
Branch: `codex/ly-production-ready-v1`  
Baseline: `SmartToken-main (2).zip`

## 1. Purpose

This package isolates the cross-team files that changed while preparing the LY integration and DAG work.

It is intentionally separate from `LY_Deliverable_v1.0.0.zip`, which contains only LY-owned deliverables.

## 2. Scope

| Module | Owner | Change type | Files |
|---|---|---|---:|
| LLC frontend / API bridge | LLC | Direct modifications and additions | 12 |
| YJR catalog evidence | YJR | Config and generated-report updates only | 9 |
| Integration runners | LY | New cross-team runners | 5 |

The package contains 32 files total: 26 source-change files plus 6 review documents.

No SYH or WYP files are included because those modules were not modified in this phase.

For paths that also appear in `LY_Deliverable_v1.0.0.zip`, the LY package is authoritative.
See [`OVERLAP_WITH_LY.md`](OVERLAP_WITH_LY.md) for the exact overlap list and merge order.

## 3. Ownership summary

### LLC

LLC code was directly modified to add the DAG view, request history, and ML plan routing.

These are not adapter-only changes. The LLC owner should review each file before committing.

See [`llc/CROSS_TEAM_README.md`](llc/CROSS_TEAM_README.md) for the exact file list.

### YJR

YJR core source code was not modified.

The changes are limited to:

1. Repairing the LMSpeed snapshot hash references.
2. Rebuilding catalog validation and quality reports.
3. Re-running the synthetic-1107 verification.

See [`yjr/CROSS_TEAM_README.md`](yjr/CROSS_TEAM_README.md) for the exact file list.

### Integration

The integration directory is LY-owned.

It adds contract-level and internal-chain runners without changing another team's runtime source.

See [`integration/CROSS_TEAM_README.md`](integration/CROSS_TEAM_README.md) for the exact file list.

## 4. What is not included

This package does not include:

- Full LLC, YJR, SYH, or WYP modules
- `node_modules/`
- `__pycache__/`
- Model weights
- Raw datasets
- Generated integration reports or screenshots

Only the changed or newly added files are packaged.

## 5. Git review boundary

The current shared workspace does not provide a tracked git baseline for these modules, so this package is a file-level review set rather than a ready-to-apply git patch.

Each module owner should:

1. Compare the included files with their own latest branch.
2. Confirm the behavior changes described in their README.
3. Commit the accepted files to their own repository.

No code was pushed to another team's git repository.

## 6. Verification summary

| Verification | Result |
|---|---|
| LLC DAG model tests | PASS |
| LLC DAG visual tests | PASS |
| LLC frontend test suite | PASS |
| YJR unit tests | 31 / 31 PASS |
| YJR RealCatalog verifier | PASS |
| Contract mock integration | 5 / 5 PASS |
| Internal 10-case integration | 10 / 10 PASS |
| Internal 30-case regression | 30 / 30 PASS |

