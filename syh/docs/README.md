# SYH 文档导航

建议阅读顺序：

1. [STATUS](STATUS.md)：已完成、验证证据和未完成的真实验收。
2. [optimizer_spec](optimizer_spec.md)：成本、约束、执行和账本口径。
3. [SOLVER_DESIGN](SOLVER_DESIGN.md)：优化数学模型、精确性和性能边界。
4. [UPSTREAM_NEXT](UPSTREAM_NEXT.md)：LY/LLC/YJR 需要交付的接口与数据。
5. [INTEGRATION_RUNBOOK](INTEGRATION_RUNBOOK.md)：安装、接入、启动及故障排查。
6. [SYH_NEXT_STEPS](SYH_NEXT_STEPS.md)：独立工作及真实联调的后续事项。
7. [ALGORITHM_WALKTHROUGH](ALGORITHM_WALKTHROUGH.md)：四个手算案例、复现命令和算法讲解依据。
8. [UPSTREAM_ACCEPTANCE](UPSTREAM_ACCEPTANCE.md)：LY 样例、YJR Catalog 与 SYH 的离线接入验收。
9. [LLC_HANDOFF_2026_11_18](LLC_HANDOFF_2026_11_18.md)：最新预测交付、适配验证和真实执行缺项。
10. [AUTODL_PREPARATION](AUTODL_PREPARATION.md)：服务器检查、Mock 部署、真实组件配置和对账命令。
11. [SERVER_INTEGRATION_2026_11_18](SERVER_INTEGRATION_2026_11_18.md)：服务器合并、真实计数校准、默认质量门槛验收及后续批准项。
12. [授权真实联调证据](authorized-live-2026-11-18/README.md)：三条自动 Direct、两条 Split 专项、Token/账本和独立答案核查。

`plan_v1.7.md`、`upstream_v1.7.md` 是开发依据；冻结 JSON 不随前端展示格式改变。
`verification*`、`live-http*`、`test-results*` 与验收目录是对应阶段的历史执行证据，不能代表每次新提交都已经重新测试。

[第五批统一验收](acceptance-stage5-py311/README.md) 覆盖测试、本地 HTTP 和合成性能验证。
[第六批统一验收](acceptance-stage6-py311/README.md) 进一步覆盖预算压力、存储故障与手算案例。
历史 GITHUB_UPLOAD.md 保留早期上传说明；现在使用 Git 同步。

## 最新功能

- [三条模型路径与优化边界](TOP_THREE_ROUTES.md)：11/20 精确排名、页面入口、API、验证和剩余工作。
