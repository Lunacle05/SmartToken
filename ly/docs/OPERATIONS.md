# LY Operations Runbook

## 1. Health check

```powershell
curl http://127.0.0.1:8101/health
```

Expected:

```json
{"status":"ok","schema_version":"1.0","splitter":"ml","models_loaded":true}
```

## 2. Authenticated request

```powershell
$token="<LY_API_KEY>"
$body='{"schema_version":"1.0","request_id":"ops-001","original_prompt":"解释数据库索引。","constraints":{"budget_usd":1,"quality_priority":"balanced","max_subtasks":4,"allow_split":true},"generation":{"temperature":0.2,"max_output_tokens":256}}'
curl -H "Authorization: Bearer $token" -H "Content-Type: application/json" -d $body http://127.0.0.1:8101/task-plan
```

## 3. Logs

Default log:

```text
ly/logs/service.jsonl
```

Each line is JSON and contains:

- timestamp
- request_id
- method
- path
- status
- client_ip
- latency_ms
- error_code

Prompt content is intentionally not logged.

## 4. Rate limiting

Default:

```text
120 requests / 60 seconds / client IP
```

Responses:

- `200`: success
- `400`: invalid request
- `401`: missing or invalid token
- `422`: invalid TaskPlan
- `429`: rate limited
- `500`: internal error

## 5. Rollback

1. Stop the current service.
2. Restore the previous model artifact directory.
3. Restore the previous code commit.
4. Restart the service.
5. Run the 30-case regression.

## 6. Monitoring

Collect metrics from the JSONL service log:

```powershell
python -X utf8 ly/scripts/collect_service_metrics.py
```

Output:

```text
ly/logs/metrics.json
```

Metrics include:

- request count
- status code counts
- error code counts
- method and path counts
- mean latency
- p50 / p90 / p95 / p99 latency

Alert thresholds:

| Rule | Threshold |
|---|---:|
| Error rate | > 5% |
| p95 latency | > 5000 ms |
| 5xx responses | > 0 |
