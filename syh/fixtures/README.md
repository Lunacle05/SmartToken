# 原始 V1.7 上游 Mock

本目录保存原交付包中的 8 份 JSON、validate_handoff.py 和原说明。原文件保持不变；本 README 是新增导航。

01 为 RunRequest，02 为 LY TaskPlan，03 为 YJR Catalog，04 为 CandidateMatrix，05 为 LLC PredictionMatrix，
06 为模型调用输入，07/08 为成功/失败回执样例。均为 Mock，不是真实预测或费用证据。

在仓库根目录验证：

```powershell
python -m syh.handoff validate syh/fixtures
python -m syh.handoff run syh/fixtures --mock --output-dir syh/logs/handoff-demo
```

输出请放到 logs，不覆盖本目录。原脚本不支持空 subtasks 的 Direct-only；SYH 验收器依据 V1.7 支持该情况。
参见 [原始交付说明](README_交付说明.md) 和 [上游清单](../docs/UPSTREAM_NEXT.md)。
