# LY Gap Closure · 2026-11-06

## 1. Completed in this round

### 1.1 Real user-traffic intake

Added:

```text
ly/docs/Real_Prompt_Audit_Protocol.md
ly/docs/Real_Traffic_Intake_Schema.md
ly/scripts/collect_real_prompts.py
ly/data/real_prompts/README.md
ly/data/real_prompts/template.csv
ly/data/real_prompts/example.csv
ly/data/real_prompts/example.normalized.csv
ly/data/real_prompts/example.stats.json
```

The example input was validated successfully:

```text
rows = 2
unique_request_ids = 2
unique_sessions = 2
duplicate_prompts = 0
languages = {"zh": 1, "en": 1}
material_rows = 1
```

### 1.2 Context and material contract

Added:

```text
ly/docs/Context_and_Material_Contract_Proposal.md
```

This proposes a sidecar contract for:

- multi-turn history
- long material
- material references
- security and retention

### 1.3 Authorization and timeout policy

Added:

```text
ly/docs/Authorization_and_Timeout_Policy.md
```

This defines:

- bearer authentication
- endpoint-level authorization
- timeout limits
- retry policy
- client retry guidance

### 1.4 PR curves

Added:

```text
ly/scripts/generate_pr_curves.py
ly/experiments/pr_curves_v1/
```

Generated per-dimension precision-recall curves for:

```text
coding
math
reasoning
knowledge
multimodal
multilingual
agents
instruction_following
```

### 1.5 Alert execution

Added:

```text
ly/scripts/check_service_alerts.py
ly/logs/sample_metrics_pass.json
ly/logs/sample_alerts_pass.json
```

The alert checker:

- reads `metrics.json`
- evaluates alert thresholds
- exits nonzero when a threshold is exceeded

### 1.6 Model stage comparison

Added:

```text
docs/Model_Stage_Comparison_v1.md
```

This compares:

1. TF-IDF + Logistic Regression
2. multilingual-e5-small + Logistic Regression
3. Active-learning targeted update

### 1.7 Version freeze preparation

Added:

```text
docs/Version_Freeze_Checklist.md
```

### 1.8 Active-learning orchestrator

Added:

```text
ly/scripts/active_learning.py
```

Subcommands:

```text
select
prefill
finalize
merge
```

## 2. Still blocked

The following remain blocked by LLC or team decisions:

1. Real user-traffic export
2. Real Token Predictor
3. Real Provider Adapter
4. Real model pool
5. Real usage / cost / latency
6. `input_refs.content` final contract

## 3. Current conclusion

LY has now completed all remaining self-contained preparation work. The next blocker is the LLC-side real traffic and provider deliverables.
