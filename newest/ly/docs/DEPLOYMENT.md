# LY Deployment Guide

## 1. Runtime

- Python 3.12+
- Required packages: `ly/requirements.txt`
- Model artifacts are stored locally under `ly/data/models/`

## 2. Environment variables

| Variable | Required | Description |
|---|---|---|
| `LY_API_KEY` | production | Bearer token for `/task-plan` and `/plans` |
| `LY_RATE_LIMIT` | optional | Requests per window; default is 120 |
| `LY_RATE_WINDOW_SECONDS` | optional | Rate-limit window; default is 60 seconds |
| `LY_LOG_PATH` | optional | JSONL request log path |

## 3. Start service

```powershell
cd SmartToken-main
$env:LY_API_KEY="<long-random-secret>"
$env:LY_LOG_PATH="ly/logs/service.jsonl"
python -X utf8 ly/scripts/serve.py --host 127.0.0.1 --port 8101
```

## 4. Endpoints

- `GET /health`
- `POST /task-plan`
- `POST /plans`

`/task-plan` and `/plans` require:

```text
Authorization: Bearer <LY_API_KEY>
```

## 5. Deployment checklist

- [ ] Set a long random API key.
- [ ] Bind the service to an internal address or private network.
- [ ] Configure rate limits.
- [ ] Enable JSONL request logs.
- [ ] Mount model artifacts on persistent storage.
- [ ] Configure process supervision.
- [ ] Configure log rotation.
- [ ] Configure monitoring and alerts.
