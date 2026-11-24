# LY Production-Ready 审查清单 v1

适用版本：`ly-v1.0.0`  
审查目标：确认从 demo-ready 达到 production-ready  
结论规则：任一 P0 项未通过，不得发布

---

## A. 数据审查

### A1. 数据来源

- [x] xRouteBench 只使用 `*_queries`
- [x] 未把 18 条模型执行记录当 18 个样本
- [x] Data A 人工复核记录可追溯
- [x] Data B 600 条 silver 数据可追溯
- [x] 80 条 gold 均为 `review_status=gold`
- [x] 80 条 gold 的来源 split 已记录
- [x] 62 条来自 train 的 gold 已明确标记为 calibration，不进入独立测试
- [ ] 新增真实 Prompt 均已脱敏和去重

### A2. 独立 gold test set

- [x] 独立测试集不少于 100 条
- [x] 独立测试集不包含任何 train 来源样本
- [ ] 使用原始问题组或语义近重复组做 group split
- [x] Direct 不少于 30 条
- [x] Split 不少于 50 条
- [ ] 中文复杂 Prompt 不少于 50 条
- [ ] hard negative 不少于 50 条
- [ ] 多语言 Prompt 20-30 条
- [ ] 隐式依赖 Prompt 不少于 20 条
- [x] 测试集已冻结版本号
- [x] 测试集文件 SHA256 已记录
- [x] 测试集未参与任何调参

### A3. 标注质量

- [ ] 至少 20% 样本完成双标
- [x] kappa 或一致率已计算
- [ ] 分歧样本已仲裁
- [ ] 仲裁记录已保存
- [ ] 标注规范版本已记录

### A4. 泄漏控制

- [x] train / valid / test 边界清晰
- [x] 无精确重复跨集合
- [ ] 无语义近重复跨集合
- [ ] 外部补充数据已标记来源
- [ ] 外部数据未混入独立测试集

---

## B. 模型审查

### B1. 模型训练

- [x] should_split 模型已训练
- [x] boundary 模型已训练
- [x] 八维分类器已训练
- [x] Sentence Transformer 已接入
- [ ] structural only、embedding only、structural + embedding 三组对照完成
- [x] 随机种子固定
- [x] 训练数据版本固定
- [x] 模型版本和 SHA256 已记录

### B2. 评估

- [x] should_split 在独立 gold test set 上已评估
- [x] boundary 在独立 gold test set 上已评估
- [x] 八维分类器在独立 gold test set 上已评估
- [x] 输出 accuracy、macro-F1、micro-F1、precision、recall
- [x] 输出混淆矩阵
- [x] 输出逐维 F1
- [x] 输出阈值和 PR 曲线
- [x] 输出置信度校准指标
- [x] 输出错误分析报告
- [ ] 输出中文、agents、multilingual、IF 分组报告

### B3. 主动学习

- [x] 已按低置信度筛选样本
- [x] 已按高分歧筛选样本
- [x] 已按错误类型筛选样本
- [x] 人工复核后加入训练池
- [x] 迭代记录完整
- [x] 最终评估仍使用独立 gold test set

---

## C. TaskPlan 审查

### C1. Schema

- [ ] `schema_version` 固定
- [ ] `request_id` 必填且唯一
- [ ] `subtasks` 只允许 0 或 2-4
- [ ] 禁止 1 个子任务
- [ ] `subtask_id` 唯一
- [ ] `depends_on` 不自指
- [ ] DAG 无环
- [ ] `input_refs` 合法
- [ ] `dimensions` 枚举合法
- [ ] `dimension_confidence` 与 `dimensions` 一一对应
- [ ] `output_type` 固定为 `text`

### C2. 语义

- [ ] Direct 保留原文
- [ ] Split 后子任务语义完整
- [ ] 子任务之间无遗漏
- [ ] 子任务之间无重复
- [ ] 隐式依赖可表达
- [x] 复杂多轮上下文策略明确
- [x] 长材料输入策略明确

### C3. `input_refs.content`

- [ ] 当前 v1.7 明确不支持
- [ ] 非空 `input_refs.content` 返回 `400 MATERIAL_NOT_SUPPORTED`
- [ ] 后续支持方案已单独设计
- [ ] 未在 v1.7 中静默扩展字段

---

## D. 服务审查

### D1. 接口

- [ ] `GET /health` 可用
- [ ] `POST /task-plan` 可用
- [ ] `POST /plans` 可用
- [ ] 默认 splitter 为 `ml`
- [ ] 失败时保守回退 Direct
- [ ] 回退原因记录在 trace 中

### D2. 生产能力

- [x] 服务认证已完成
- [x] 授权边界已明确
- [x] 限流已启用
- [x] 超时策略已配置
- [x] 重试策略幂等
- [x] 请求日志结构化
- [x] 日志包含 `request_id`
- [x] 日志不泄露敏感 Prompt
- [x] 监控指标可采集
- [x] 告警规则已配置
- [x] 生产部署文档完成
- [x] 回滚方案完成

---

## E. 前端审查

### E1. DAG

- [x] Direct 正确显示为单节点
- [x] Split 正确显示 2-4 节点
- [x] 边正确来自 `depends_on`
- [x] 节点显示 `instruction`
- [x] 节点显示 `dimensions`
- [x] 节点显示 `dimension_confidence`
- [x] 节点显示 `input_refs`
- [x] 节点显示执行状态
- [x] 支持节点详情
- [x] 支持缩放和拖拽
- [x] 支持错误状态高亮

### E2. 历史与适配

- [x] 请求历史可查看
- [x] 可按 `request_id` 回看
- [x] 错误状态可视化
- [x] 桌面端截图验证通过
- [x] 移动端截图验证通过
- [x] 前端自动化测试通过

---

## F. 团队联调审查

### F1. 合同

- [ ] `TaskPlan v1.7` 合同校验通过
- [ ] YJR `validate_plan` 可用
- [ ] SYH 合同可解析
- [ ] LLC `task_plans.json` 校验通过
- [ ] 统一 `request_id` 贯穿全链路

### F2. 真实链路

- [ ] YJR 真实调用 LY `/task-plan`
- [ ] YJR 输出真实 `CandidateMatrix`
- [ ] LLC 输出真实 `PredictionMatrix`
- [ ] SYH 输出真实 `OptimizationDecision`
- [ ] SYH Runner 输出真实 `RunResult`
- [x] 5 条 Mock 端到端通过
- [x] 10 条真实端到端通过
- [x] 30 条统一测试集通过或失败可解释
- [x] YJR 真实目录已集成并通过验收

### F3. 失败与计费

- [ ] Direct 路径可运行
- [ ] Split 路径可运行
- [ ] 无候选路径可明确失败
- [ ] 超预算路径输出 infeasible
- [ ] LLM 失败路径保留状态
- [ ] 真实 Token 和费用可对账
- [ ] 重复 `request_id` 不重复计费

---

## G. 生产发布审查

- [ ] 全部单元测试通过
- [ ] 全部合同测试通过
- [ ] 30 条回归通过
- [x] 独立 gold test set 报告归档
- [ ] Sentence Transformer 对照报告归档
- [ ] 真实 Prompt 审查报告归档
- [ ] 主动学习迭代记录归档
- [ ] artifact manifest 完成
- [ ] 数据 manifest 完成
- [ ] 模型 manifest 完成
- [ ] release notes 完成
- [ ] Git commit 完成
- [ ] Git tag 完成
- [ ] 部署文档完成
- [ ] 运维文档完成
- [ ] 安全审查完成

---

## H. 最终放行规则

| 等级 | 规则 |
|---|---|
| P0 | 未通过不得发布 |
| P1 | 可带已知问题发布，但必须写入 release notes |
| P2 | 可延后，但必须列入下一版本计划 |

### P0 必须全部满足

- [x] 独立 gold test set 建立并通过泄漏检查
- [ ] 10 条真实端到端通过
- [ ] 30 条统一测试集通过或失败可解释
- [ ] DAG 图形化完成
- [ ] Sentence Transformer 对照实验完成
- [ ] 服务认证、限流、日志、监控完成
- [ ] 版本冻结和 Git tag 完成

### P1 建议满足

- [ ] kappa 达到可接受水平或仲裁记录完整
- [x] 错误分析报告完成
- [ ] 主动学习迭代记录完成
- [ ] 移动端适配复查完成

### P2 可延后

- [ ] 复杂多轮上下文完整支持
- [ ] 长材料输入完整支持
- [ ] 完整报告导出深度整合
- [ ] 更高阶模型部署优化

---

## I. 证据路径

| 类别 | 建议路径 |
|---|---|
| 独立测试集 | `ly/data/eval/gold_independent/` |
| gold 测试报告 | `ly/experiments/gold_test_v1/` |
| Sentence Transformer 报告 | `ly/experiments/sentence_transformer_v1/` |
| 真实 Prompt 审查 | `ly/experiments/real_prompt_audit_v1/` |
| 团队集成 fixtures | `integration/fixtures/` |
| 团队集成报告 | `integration/reports/` |
| 单次请求 trace | `integration/runs/{request_id}/` |
| 发布文档 | `docs/RELEASE_NOTES_v1.md` |
| 复现实验文档 | `docs/REPRODUCIBILITY.md` |
| 最终审查清单 | `docs/LY_Production_Ready_Review_Checklist_v1.md` |

