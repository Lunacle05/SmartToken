# LY Part 2 · LLC Missing Deliverables

Date: 2026-11-06

## 1. Purpose

This document records the LLC deliverables that are still missing for LY Phase 2 production integration. Interfaces are already reserved in:

```text
integration/llc_interfaces.py
```

## 2. Missing deliverables

| Deliverable | Required by LY | Current state | Interface |
|---|---|---|---|
| Real user traffic logs | Phase 5 audit | Missing | `get_user_traffic_source()` |
| Real Token Predictor | Phase 2 production chain | Missing | `get_real_token_predictor()` |
| Real Provider Adapter | Phase 2 real execution | Missing | `get_real_provider_adapter()` |
| Real model pool | Candidate filtering and prediction | Missing | `get_real_token_predictor()` |
| Real provider usage | Cost and latency reconciliation | Missing | `get_real_provider_adapter()` |
| Real session/context fields | Multi-turn and material support | Missing | `get_user_traffic_source()` |
| Real material reference | `input_refs.content` support | Missing | `get_user_traffic_source()` |
| Real quality evidence | Per-prompt quality validation | Missing | Not part of the current LY contract |

## 3. Required user traffic fields

```text
request_id
session_id
timestamp
language
original_prompt
turn_index
has_material
material_reference
```

LY needs at least:

- 100-200 real user prompts
- 50 hard negatives
- 50 Chinese complex prompts
- 20-30 multilingual prompts
- 20 implicit-dependency prompts

## 4. Required PredictionMatrix fields

```text
schema_version
request_id
predictor_version
predictions[]
```

Each prediction must include:

```text
subtask_id
model_id
input_tokens_est
output_tokens_est
```

## 5. Required provider response fields

```text
schema_version
request_id
subtask_id
model_id
status
text
input_tokens
output_tokens
usage_source
latency_ms
error
```

## 6. Current integration boundary

The current internal 10/30 chain uses:

```text
real LY
real YJR mock Catalog for execution
RealCatalog audit
deterministic LLC-compatible predictor
real SYH optimizer and runner
mock LLM adapter
```

It does not yet use:

```text
real user traffic
real LLC Token Predictor
real provider calls
real usage
real cost reconciliation
```

## 7. Fail-closed rule

The reserved interfaces raise `NotImplementedError`. They must not return mock data.

