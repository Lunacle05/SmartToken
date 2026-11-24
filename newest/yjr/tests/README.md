# 测试

真实目录补齐新增 test_real_catalog.py：以真实快照检查 7 个型号、官方价格档、冻结字段、版本/分数来源、评级/区间变换、可执行池与离线核查分离，并故障注入验证同源/哈希校验。最终记录在 data/catalog/verification.txt。旧 Mock 测试只用于回归，不参与真实目录数据。

11/07 前新增 test_evaluation.py（验证阈值、平衡权重、测试标签不影响选择）、test_components.py（输入表单交互/注入 LY/预测矩阵与费用）、test_constraints.py（独立手算预算与上下文等值和不足）。本轮全套 23 项测试通过，无 SKIP。

仓库根：`python -B -m unittest discover -s yjr/tests -v`。完整 UI 验证需安装 requirements-ui.txt；缺依赖明确 SKIP。

覆盖：八维训练/推理/重载、固定种子、手算 F1、样本/组/重复文本泄漏、空数据及缺失训练类别；Catalog 原协议、未知质量、单维门槛、可用性/模态/工具/窗口排除；DAG 环/缺依赖/引用/重复 ID；Streamlit 任务选择及错误交互；只读复用 SYH RunService，检查 Mock 完成、Direct-only、无候选、零预算和预测窗口不足。没有修改或另造 SYH 求解器。
