# Authorization and Timeout Policy

## 1. Authentication

LY uses a bearer token:

```text
Authorization: Bearer <LY_API_KEY>
```

## 2. Authorization boundary

| Endpoint | Authenticated | Notes |
|---|---|---|
| `GET /health` | No | health probe only |
| `POST /task-plan` | Yes | TaskPlan v1.7 |
| `POST /plans` | Yes | LLC adapter |

## 3. Timeouts

LY inference is synchronous. Recommended limits:

| Component | Limit |
|---|---:|
| Request body | 1 MB |
| Health probe | 2 seconds |
| TaskPlan generation | 30 seconds |
| Service shutdown | 5 seconds |

## 4. Retry policy

LY does not automatically retry model inference.

Reason:

- repeated inference can produce inconsistent plans
- no provider bill is incurred by LY itself
- client retry must preserve the same `request_id`

## 5. Recommended client retry

| Failure | Retry |
|---|---|
| Network timeout | once, after 2 seconds |
| `429` | do not retry |
| `5xx` | once, after 5 seconds |
| validation error | do not retry |

## 6. Monitoring

Collect metrics with:

```powershell
python -X utf8 ly/scripts/collect_service_metrics.py
```

Check alerts with:

```powershell
python -X utf8 ly/scripts/check_service_alerts.py --metrics ly/logs/metrics.json
```
