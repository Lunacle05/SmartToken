# API 入口

本目录负责 SYH 的 HTTP 入口，正式请求为 `POST /api/v1/run`，请求/响应遵循冻结 JSON V1.0。

- `api.py`：`create_app(service)` 接入 RunService；未配置上游时返回 503。
- `mock_api.py`：显式 Mock 服务，使用本机 SQLite 保存结果。
- `runtime_api.py`：从 `SMARTTOKEN_SERVICE_FACTORY=模块:工厂函数` 加载团队集成服务。

在仓库根目录、已安装 SYH 依赖的环境中启动 Mock：

```powershell
python -m uvicorn syh.app.mock_api:app --host 127.0.0.1 --port 8000
```

访问 `/docs` 查看接口。相同 request_id 和内容复用结果；改内容需新 ID。
真实模块的配置和安全凭据说明见 [联调手册](../docs/INTEGRATION_RUNBOOK.md)。
当前 LLC 的网页执行接口尚未直接接入此入口，不要把 Mock 服务视为真实模型服务。
