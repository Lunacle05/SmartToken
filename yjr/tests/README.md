# 测试

仓库根：`python -B -m unittest discover -s yjr/tests -v`。完整 UI 验证需安装 requirements-ui.txt；缺依赖明确 SKIP。

覆盖：八维训练/推理/重载、固定种子、手算 F1、样本/组/重复文本泄漏、空数据及缺失训练类别；Catalog 原协议、未知质量、单维门槛、可用性/模态/工具/窗口排除；DAG 环/缺依赖/引用/重复 ID；Streamlit 任务选择及错误交互；只读复用 SYH RunService，检查 Mock 完成、Direct-only、无候选、零预算和预测窗口不足。没有修改或另造 SYH 求解器。
