# Context and Material Contract Proposal

## 1. Current limitation

TaskPlan v1.7 supports:

```text
original_prompt
input_refs: ["original_prompt", "T1.output", ...]
```

It does not support:

1. multi-turn history
2. long material content
3. external file references
4. session memory

## 2. Recommended direction

Use a **sidecar context contract** rather than silently extending v1.7.

## 3. Sidecar object

```json
{
  "schema_version": "1.0",
  "request_id": "req-001",
  "session_id": "sess-001",
  "turn_index": 2,
  "history": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ],
  "materials": [
    {
      "material_id": "mat-001",
      "type": "text/csv",
      "length": 120000,
      "storage_uri": "material://uploads/abc",
      "checksum": "sha256:..."
    }
  ]
}
```

## 4. RunRequest additions

Future v1.8 may add:

```json
"context": {
  "session_id": "sess-001",
  "turn_index": 2,
  "history_ref": "context://sessions/sess-001/turns/0-1",
  "material_refs": ["mat-001"]
}
```

The service must never inline the full content in `RunRequest`.

## 5. Processing rules

1. Fetch context only after authentication.
2. Enforce a maximum context window per model.
3. Record the exact context bytes sent to each model.
4. Never log material content.
5. Reject requests when required context cannot be loaded.

## 6. Security

The sidecar contract must define:

- tenant ownership
- access control
- retention period
- deletion policy
- encryption at rest
- audit trail

## 7. Next step

The team should approve the sidecar contract before implementation.
