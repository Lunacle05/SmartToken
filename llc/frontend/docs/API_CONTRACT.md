# SmartSpace API Contract (v1)

前端默认 `DEMO_MODE=true`。若切换为后台，以下接口应由受认证的服务实现。

## 1. POST `/api/chat`

Request:

```json
{
  "sessionId": "chat-...",
  "messages": [
    {"role": "user", "content": "请优化客服 token 成本"}
  ]
}
```

Response:

```json
{
  "reply": "建议先采集真实 usage，再做质量不下降的 A/B 对照..."
}
```

前端当前使用非流式回复。后续支持 SSE/streaming 时，可在 `js/services/chat-service.js` 增加流式处理。

## 2. POST `/api/reports/generate`

Request:

```json
{
  "sessionId": "chat-...",
  "messages": [
    {"role": "user", "content": "希望降低 token 消耗且不损失满意度"},
    {"role": "assistant", "content": "建议建立基线并开展 A/B 测试"}
  ]
}
```

Response:

```json
{
  "report": {
    "id": "rep-uuid",
    "sessionId": "chat-...",
    "title": "客服助手 Token 优化报告",
    "scenario": "客服与售后",
    "createdAt": "2026-10-24T00:00:00.000Z",
    "source": "backend",
    "summary": "执行摘要...",
    "metrics": {
      "baselineTokens": null,
      "optimizedTokens": null,
      "baselineQuality": null,
      "optimizedQuality": null,
      "evaluatedSamples": null,
      "qualityUnit": "5 分制"
    },
    "findings": ["关键发现 1", "关键发现 2"],
    "recommendations": [
      {
        "priority": "P1",
        "title": "短答模板",
        "reason": "压缩重复说明，不删除关键步骤",
        "steps": ["建立模板", "试运行", "评估"],
        "validation": "比较 Token 消耗、质量评分和任务完成率"
      }
    ],
    "roadmap": [
      {
        "label": "阶段一",
        "title": "建立基线",
        "detail": "收集 Token usage 与质量评测数据"
      }
    ],
    "methodology": "样本选择、统计口径、质量指标和限制..."
  }
}
```

### 指标采集责任

`metrics` **必须来自可追溯的真实数据**，不可直接将 LLM 生成的百分比当作实际效果。建议由以下后端模块提供：

- **Token Usage**：供应商账单/usage、prompt_tokens、completion_tokens、模型名、单价；
- **Quality Evaluation**：满意度、正确性、任务完成率、质量门槛、评估样本；
- **Experiments**：基线版本与优化版本在可比样本下的 A/B 结果；
- **Report Composer**：将统计结果与模型建议统一组装为报告。

若尚未采集，`baselineTokens`, `optimizedTokens`, `baselineQuality`, `optimizedQuality`, `evaluatedSamples` 均填 `null`，界面会显示 `—` 而不是虚构数字。

### 扩展建议

后续可新增：
- `GET /api/reports`：查询客户的历史报告；
- `GET /api/reports/:id`：获取报告详情；
- `GET /api/reports/:id/export?format=pdf|md`：后端生成的可审计交付物；
- `GET /api/sessions`、`POST /api/sessions`：登录后会话持久化；
- `GET /api/experiments/:id`：分实验的 token/质量指标。

## 3. 本地数据安全

当前 `localStorage` 仅用于原型，不适合企业客户的敏感对话数据。正式生产请迁移到服务端数据库，并增加租户隔离、认证、授权、数据保留和删除策略。

> 公开部署前务必为 `../../llm/server/index.js` 增加完整账户管理与限流；现有共享密码只用于演示。

## 4. ML / DL / 执行模块（新版）

前端建议的 ML/DL 接口见 [FRONTEND_ML_DL_INTEGRATION.md](FRONTEND_ML_DL_INTEGRATION.md)。
请以 [ML_DL_接口约定.md](ML_DL_接口约定.md) 作为 ML→DL 数据约定的唯一原始依据；新 HTTP 路径是 SmartSpace 提议，并非同学已交付服务。
