# Real Prompt Audit Protocol

## 1. Purpose

This protocol defines how LY ingests and audits real user-traffic prompts. It separates:

1. `benchmark-real` prompts from public datasets
2. `user-traffic` prompts from actual product requests

Only `user-traffic` prompts may be used to claim production-distribution validation.

## 2. Intake requirements

LLC must provide a CSV or JSONL export containing:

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

Recommended optional fields:

```text
user_role
device_type
source_page
conversation_length
prior_context_summary
```

## 3. Privacy and deduplication

1. Remove user identifiers, emails, phone numbers, tokens, and secrets.
2. Replace long material content with a storage reference.
3. Preserve the original prompt text used by the model.
4. Exact duplicate prompts must be removed.
5. Semantically near-duplicate prompts must be grouped.
6. Each group must stay on one side of train / valid / test.

## 4. Required audit set

| Category | Minimum count |
|---|---:|
| Real user-traffic prompts | 100 |
| Hard negatives | 50 |
| Chinese complex prompts | 50 |
| Multilingual prompts | 20 |
| Implicit-dependency prompts | 20 |

The same prompt may satisfy multiple categories, but the audit report must count each category separately.

## 5. Annotation fields

Each audited prompt must receive:

```text
prompt_id
source
language
should_split
task_count
boundary_label
dependency_mode
global_constraints
coverage_tags
review_status
annotator
```

For the eight dimensions:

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

## 6. Review workflow

1. Ingest raw logs.
2. Normalize fields.
3. Deduplicate exact prompts.
4. Group semantic near-duplicates.
5. Sample the required categories.
6. Pre-label with the current production model.
7. Human-review every selected prompt.
8. Resolve disagreements.
9. Freeze the reviewed audit set.
10. Evaluate the production model.
11. Select new active-learning samples from low-confidence and high-error rows.

## 7. Acceptance

The audit is complete only when:

- every required category meets its minimum count
- all prompts are de-identified
- exact and semantic duplicate checks pass
- all selected rows are human-reviewed
- model evaluation and error analysis are archived
- active-learning follow-up is recorded
