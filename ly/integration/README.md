# Team Integration Workspace

This directory is reserved for cross-team integration artifacts.

## Purpose

It will hold:

- Contract fixtures
- Unified end-to-end cases
- Real integration request traces
- Team regression reports

## Intended structure

```text
integration/
  fixtures/
    unified_30/
  reports/
  runs/
    {request_id}/
      01_run_request.json
      02_task_plan.json
      03_models.json
      04_candidate_matrix.json
      05_prediction_matrix.json
      06_call_llm_input.json
      07_llm_call_result.json
      08_optimization_decision.json
      09_run_result.json
      10_trace.json
```

## Current status

Created: 2026-11-05

Current contents:

- `fixtures/`: reserved, currently empty
- `reports/mock_5/`: five passing contract-level Mock end-to-end cases
- `runs/`: not yet created; will be generated only when real end-to-end cases begin

## Mock integration result

Command:

```powershell
python -X utf8 integration/team_e2e_mock.py
```

Result:

```text
5 / 5 PASS
```

Covered cases:

1. `simple_direct`
2. `sorting_2_steps`
3. `interest_3_steps`
4. `parallel_3_steps`
5. `report_4_steps`

These cases validate the frozen LY, YJR, LLC, and SYH JSON contracts and the SYH optimizer/runner. They do **not** call a real LLM provider.

## Internal integration results

### 10-case internal chain

Command:

```powershell
python -X utf8 integration/team_e2e_internal_10.py
```

Result:

```text
10 / 10 PASS
```

Boundary:

```text
real LY / YJR / LLC-predictor / SYH internals
mock LLM adapter only
```

### 30-case unified internal regression

Command:

```powershell
python -X utf8 integration/team_e2e_internal_30.py
```

Result:

```text
30 / 30 PASS
LY split accuracy: 100%
```

The 30-case set contains:

- 15 Direct cases
- 14 Split cases
- 1 four-step complex case
