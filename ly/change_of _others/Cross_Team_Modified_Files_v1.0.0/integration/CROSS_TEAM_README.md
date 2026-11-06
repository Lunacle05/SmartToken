# Integration Change Set

Date: 2026-11-06  
Owner: LY

## 1. Summary

This directory contains LY-owned cross-team integration runners.

These files do not modify LLC, YJR, SYH, or WYP source code. They call the existing team modules and preserve their contracts.

## 2. Added files

| File | Purpose |
|---|---|
| `llc_interfaces.py` | Reserved interfaces for LLC's missing real traffic, Token Predictor, provider, and model-pool deliverables. |
| `team_e2e_mock.py` | Five-case contract-level mock chain. |
| `team_e2e_internal_10.py` | Ten-case internal LY / YJR / LLC-predictor / SYH chain. |
| `team_e2e_internal_30.py` | Thirty-case unified internal regression. |
| `README.md` | Integration scope, commands, and boundaries. |

## 3. Boundary

These runners verify internal contracts only.

They do not:

- Call a real LLM provider.
- Use LLC's real Token Predictor.
- Use real user traffic.
- Claim real production latency, usage, or cost.

The YJR RealCatalog is used as an audit layer, not as proof that the models are callable.

## 4. Verification

Commands:

```powershell
python -X utf8 integration/team_e2e_mock.py
python -X utf8 integration/team_e2e_internal_10.py
python -X utf8 integration/team_e2e_internal_30.py
```

Results:

```text
5 / 5 PASS
10 / 10 PASS
30 / 30 PASS
```

## 5. Commit guidance

These files are LY-owned. Commit them to the shared integration workspace, not to another team's module.

