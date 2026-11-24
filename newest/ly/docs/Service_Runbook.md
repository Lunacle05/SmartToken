# LY Service Runbook

## Start

```powershell
$env:LY_API_KEY="<secret>"
python -X utf8 ly/scripts/serve.py --host 127.0.0.1 --port 8101
```

## Verify

```powershell
curl http://127.0.0.1:8101/health
```

## Logs

```text
ly/logs/service.jsonl
```

## Common errors

| Code | Meaning |
|---|---|
| `UNAUTHORIZED` | Missing or invalid Bearer token |
| `RATE_LIMITED` | Too many requests |
| `INVALID_REQUEST` | malformed JSON or request |
| `INVALID_TASK_PLAN` | generated plan failed validation |
| `INTERNAL_ERROR` | unexpected service failure |
