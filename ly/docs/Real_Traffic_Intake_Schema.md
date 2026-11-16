# Real Traffic Intake Schema

## 1. CSV template

LLC should deliver:

```text
ly/data/real_prompts/user_traffic.csv
```

Required columns:

```text
request_id,session_id,timestamp,language,original_prompt,turn_index,has_material,material_reference
```

Example:

```csv
request_id,session_id,timestamp,language,original_prompt,turn_index,has_material,material_reference
u-0001,s-0001,2026-11-06T10:00:00Z,zh,先分析这份报告，再总结三条建议。,0,false,
u-0002,s-0002,2026-11-06T10:05:00Z,en,"Read the attached CSV, clean it, and summarize the results.",0,true,material://uploads/abc123
```

## 2. Validation rules

| Field | Rule |
|---|---|
| `request_id` | non-empty, globally unique |
| `session_id` | non-empty |
| `timestamp` | ISO-8601 |
| `language` | `zh`, `en`, or BCP-47-like tag |
| `original_prompt` | non-empty, 1-20,000 characters |
| `turn_index` | non-negative integer |
| `has_material` | boolean |
| `material_reference` | required when `has_material=true` |

## 3. De-identification

The export must not contain:

- usernames
- emails
- phone numbers
- API keys
- access tokens
- raw file contents

Material must be referenced, not embedded.
