# SmartToken V5.3 · YJR 模型池与参考费用接入

日期：2026-11-23。基于使用者上传的 `SmartToken_ModelPool_Pricing_Source.zip` 与先前的 V5.2 UI/API 代码切片。

## 一、查明的事实

- `syh/course_factory.py` 原本只登记一个可执行模型 `qwen3-8b`（`provider=course_mock`），Token 单价配置为 `0/0`。因此可执行路由无法选择其他 Provider；这个零费率也**不能代表本地计算的实际总成本**。
- `yjr/configs/models.json` 提供 **7 个历史候选模型**及按百万 Token 计的输入/输出美元单价。七个模型均配置 `callable: false`，其来源记录在 `yjr/configs/model_sources.json`；部分价格是分层价格或峰值上界，**不是每次调用的精确账单**。
- YJR 当前质量证据配置 `quality_policy.json` 的 `evidence_snapshot_sha256`（前缀 `ef9e4f56`）与实际 `lmspeed.snapshot.json`（前缀 `425ef909`）不一致。**本次没有更改质量证据、哈希或质量评分，也没有使用其结果冒充质量最优。**
- 上传的代码切片未包含 `llc/llm/adapter/` 的真实 Provider 适配器与 `llc/artifacts/` 的训练权重/模型配置文件，无法证明外部模型已能执行，也不能得知 LLC 预测器到底覆盖哪几个 YJR 模型 ID。

## 二、V5.3 实际修改

### 1. YJR 历史报价自动加载（不进入可执行模型池）

- `syh/course_factory.py`、`syh/team_integration.py`：如果本地有 `yjr/configs/models.json`，默认加载成只读参考模型池；可用 `SMARTTOKEN_YJR_REFERENCE_CATALOG` 指定另一份受控配置。
- `syh/src/reference_model_pool.py`：严格校验唯一模型 ID、非负有限价格、输入模态、上下文窗口和工具能力；读取 YJR 的价格来源说明，保留峰值/分层报价的标识；所有参考模型一律强制 `callable=false`。

### 2. 真正的逐任务报价计算（明确估算边界）

- 新增 `syh/src/reference_quotes.py`：基于当前 Direct / Split 路线**实际返回的每步 Token 预测量**和 YJR 的单价计算各模型每步及整条路线的参考费用。`Decimal` 计算公式：

  `（输入 Token × 输入 USD/百万 + 输出 Token × 输出 USD/百万）/ 1,000,000`

- 对每条可执行路线展示 7 模型的单模型参考报价，并计算**仅按价格**的逐步骤最低价模型组合。后者不受质量证据支持，不可直接执行。
- 显式保留 `token_basis=existing_executable_route_llc_token_proxy`、`pricing_basis=yjr_historical_reference_not_live`、`cost_scope=task_steps_only_excludes_planner_merge_retries` 以及 `runnable=false`。这些 Token 来自当前 Qwen 路线，**不是 LLC 为外部七个模型分别做的独立预测**，因此跨模型费用仅作同基准参考。
- `syh/src/service.py`：`POST /api/v1/routes` 预览响应额外包含 `reference_quote_comparison`；对 `/api/v1/run`、正式 SYH 求解器、候选过滤和真实执行没有改动。

### 3. 工作台新增一块简洁的报价比较

- 新增 `llc/frontend/js/core/reference-quotes.js`，修改 `llc/frontend/js/core/formal-routes.js` 与 `llc/frontend/css/chat.css`。
- 在当前选择的 Direct 或 Split 路线下显示「YJR · 参考模型报价」，默认只展示最低单价参考组合和报价模型数量；点击「展开逐模型报价」查看 7 个模型的 T1–T4 各步费用、输入/输出单价及总价。
- 不给参考模型添加「执行」按钮；页面仍然只允许选择由真正可执行模型构成的三种 SYH 路线。
- 当新服务尚未返回 `reference_quote_comparison` 时，保留 V5.2 原有的只读价格列表作为兼容回退。

## 三、安装（使用 V5.2 的本地完整项目）

1. 备份 `C:\Users\Lucinda\SmartToken_Course_Run`（至少备份上述修改涉及的文件）。
2. 把 `SmartToken_V53_ModelPool_Pricing_PATCH_FROM_V52.zip` 解压到 `C:\Users\Lucinda\SmartToken_Course_Run`，保持目录结构并覆盖对应代码。**不要删除 `.git`、`.venv` 或已有模型权重**。
3. 确认根目录仍存在 `yjr/configs/models.json` 与 `yjr/configs/model_sources.json`；本次补丁不会覆盖你们冻结的原始模型配置/质量快照。
4. 用你们已经验证的方式启动：

   ```powershell
   cd "$env:USERPROFILE\SmartToken_Course_Run"
   .\scripts\stop_services.ps1
   .\scripts\start_course_mock.ps1
   ```

   若操作系统的数字签名策略阻止启动，请先审查脚本内容再按你已使用的本机临时策略处理；不要改变全局系统策略。
5. 打开 `http://127.0.0.1:6007/index.html`，按 `Ctrl + Shift + R`。提交「先整理订单数据，再分别计算各类商品的增长率、分析用户反馈，最后综合这些结果生成报告」。在三策略下方应该出现「YJR · 参考模型报价」。选择不同结构时，参考价格会相应变化。网关版本仍会显示 `unified-v5.2`，因为本次没有改变 Node 网关协议版本。

## 四、验收与复现

```powershell
# 在正确项目根目录
.\.venv\Scripts\python.exe -m unittest discover -s syh/tests -p "test_reference_*.py" -v
cd llc\frontend
npm run test:unified
```

本次环境结果：SYH 相关测试 15/15 通过；Node `npm test`、`test:unified` 通过；JavaScript 语法检查与 Python `compileall` 通过。针对 `RunService.preview_routes()` 增加了参考模型不进入执行路由、七模型价格出现在响应中的专项测试。没有在用户本机验证实际 LY 权重、训练 LLC 预测器、外部 Provider 或 Windows 启动。

## 五、真正做到多模型执行还缺什么？

这次**没有也不应该**把 `callable:false` 强改为 `true`。正式多模型路由还需要：

1. 每个可调用模型的真实 Provider Adapter、模型部署名和可获得的用量回执；API Key 必须留在本机环境变量里，绝不上传。
2. LLC 训练的预测器 `model_config.json` 中确实覆盖对应 `model_id`，且每个模型输入 Token 计数器与 Provider 格式一致；否则需补齐训练/映射或标为无法预测。
3. YJR 模型当前可用性与完整质量证据、快照哈希复核。只有证据可比，SYH 的「均衡 / 质量优先」才有依据作出不同模型选择。
4. 真实可执行模型列表通过 `compose_service()` 的候选、预测、Adapter 三方 ID 一致性验证，并以至少两个不同 Provider 的真实回执完成端到端测试。

在这四项完成前，工作台可以**诚实地比较多模型历史报价**，但是可执行路线仍只有 Qwen。这个限制与本次新增的参考价格区域是两种不同状态，不能混称为「多模型真实执行已经完成」。
