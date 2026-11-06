# InputRefs Content Design

## 1. Current behavior

TaskPlan v1.7 does not support material content.

If `input_refs.content` is present, the LY service returns:

```text
400 MATERIAL_NOT_SUPPORTED
```

## 2. Required decision

The team must choose one:

1. Extend the contract to v1.8.
2. Use a sidecar material contract.

## 3. Required fields

Any future material contract must define:

- material ID
- content type
- content hash
- length
- storage reference
- access policy
- retention policy
- context-window reservation
- truncation policy

## 4. Non-goals

- Do not silently concatenate long material into a prompt.
- Do not send only a filename.
- Do not log material content.
