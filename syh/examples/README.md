# 合成联调样例

本目录提供不依赖真实 ML/DL/API 的文件交付与结果样例。

- [handoffs](handoffs/README.md)：5 个复杂任务和 1 个 Direct-only 的完整输入包。
- [handoff_results](handoff_results/README.md)：对应历史回放结果，另含用量缺失失败案例。
- `build_handoffs.py`：按固定规则生成 6 份合成包；会写入 handoffs，普通验证无需运行。

所有文本、预测和执行结果均为 Mock，不可用作真实正确率、质量或节省率结论。
每个案例目录均有验证或回放命令，命令从仓库根目录执行。
