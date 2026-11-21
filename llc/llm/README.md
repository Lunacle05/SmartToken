# 网关与可选 LLM 实验

`server/index.js` 提供网页与 API 转发。正常启动使用 `python scripts/run.py web`：绑定 loopback、要求 Basic 登录，并强制 `SMARTTOKEN_PLAN_ONLY=1`，聊天、报告生成与任务执行端点返回 405。

完整 Prompt 源在 `server/prompts.js` 和 `../ml/hybrid/prompts.py`，可阅读的确定性导出在 `../prompts/exports/`。版本、Schema、示例请求和推理参数见 `../docs/LLM_EXPERIMENTS.md`。

`adapter.py`、旧单任务执行器和 Node 生成逻辑保留为研究代码，默认启动器不会启用。可选 ML/LLM 规划实验需要用户自行准备匹配的 Ollama 模型；这不代表网站已部署或会执行五个参考模型，也不代表做过 LoRA/SFT。

固定 Qwen tokenizer 仅供旧执行研究接口使用，普通 Token 预测和只推荐网页不需要它。默认数据与小型预测模型的复现见 `../docs/REPRODUCE.md`。
