# SmartToken main (9) 四人联通精确补丁

## 结论

上传的 `SmartToken-main (9).zip` 已有 LY、LLC、YJR、SYH 绝大多数文件，
但属于**只合入 3 个 LLC 页面/网关改动、漏合入 SYH 真正接线与新 Real 页面**的状态。

经逐字节检查，与之前已构建并做过 Mock 接口测试的整合版相比：
- 缺少 17 个新增文件
- 3 个旧版 SYH 文件需要替换：`syh/app/api.py`、`syh/src/service.py`、`syh/team_integration.py`
- 额外有 SYH 两个完全重复目录共 46 个文件，可以经 SHA 校验后删除

这个补丁**只包含缺少的 17 个文件、3 个需要替换的 SYH 文件**
（其中有自动核对删除重复目录的 Python 工具），不会改已有的 LLC 新功能与 LY 训练数据。

## Windows + GitHub Desktop 使用

1. 先在 GitHub Desktop 中为当前仓库建新分支，例如 `integration/four-team-real-main9`。
2. 菜单 `Repository → Show in Explorer`，找到 GitHub 克隆的仓库**根目录**（里面应有 `llc/`、`ly/`、`syh/`、`yjr/`）。
3. 将本补丁 ZIP 里的 `SmartToken-main/` **里面的文件**直接复制进该仓库的根目录，允许覆盖同名 SYH 三个文件。**绝对不要删除 `.git` 文件夹，也不要复制成嵌套 `SmartToken-main/SmartToken-main/`**。
4. 可在项目根目录运行 `python scripts/cleanup_syh_duplicates.py`，它先核对原始重复文件 SHA，确认没有组员修改后才会删除 `syh/src/src/` 和 `syh/src/tests/`；如果失败，先保留并人工审查。
5. GitHub Desktop 的 **Changes** 中应看到：新建 17 个文件、更新 SYH 3 个文件，并在执行清理后看到 46 个重复文件删除（数量可能因之前部分已合并而变化）。
6. 联通自测（从项目根目录运行，Python 依赖安装好以后）：

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -m pytest -q syh/tests/test_four_team_integrated.py syh/tests/test_ly_client_http.py
python scripts/smoke-integrated-gateway.py
node --check llc/llm/server/index.js
```

**新增加的集成测试通过，不等于真实 Provider 权重和运行环境已经验收。**

## 页面和端口

- `http://127.0.0.1:6007/index.html`：SYH 原三类 Top-3 **模拟**。
- `http://127.0.0.1:6007/real.html`：LY 八头正式计划 → YJR 候选 → LLC Token Predictor → SYH Runner 的 **Real 页面**。
- `http://127.0.0.1:6006/recommendations.html`：LLC 最新**独立历史参考预测**，仍然是 plan-only。

**Windows 启动流程**请参考补丁中的
`SmartToken-main/docs/integration/FOUR_MEMBER_REAL_AND_DEMO.md`
（包含服务要求与 Linux Bash 脚本）；你之前下载的
`SmartToken_main8_Windows_启动与前端使用指南.md`
中的 PowerShell 命令也适用于合并补齐后的 main (9) 项目。

特别是 **Real 需要**：
- LY 原有完整大 Encoder + `:8101/task-plan` / `GET /health` 八头 + Data B ML；
- LLC 预测的兼容 Encoder 和 Qwen tokenizer；
- 本地 Ollama `qwen3:8b` 与模型；
- `SMARTTOKEN_LY_API_KEY`、`SMARTTOKEN_SERVICE_FACTORY` 等按同一机器正确配置。

当前真正可调用模型只有 `qwen3-8b` 一款；**不是五款真实模型联通**。
SYH Demo、LLC 参考预测显示的预计 Token 不得标记为本次真实调用的 Usage。

## 必须说明的质量和数据限制

- 用户未上传的 470MB 真实 LY Encoder 仍需自行从本机/正确 Git LFS 对象获取；
  目前 ZIP 中的 `model.safetensors` 仍是 134 字节 Git LFS 指针。
- YJR LMSpeed 质量快照 SHA 不符，以及 LY 原本的标注源 / 权重哈希测试，
  都不是此次补丁造成；不要直接改哈希掩盖证据。
- Mock 通过≠真实 Ollama Provider 通过。真正开机后应尝试 Direct 与 DAG，
  保存 `/api/v1/runs/{request_id}/view` 的实际运行证据。
- 补丁生成时未重训、未改标注和冻结数据，也未删除 LLC 的最新独立发布系统。
