# 2026-11-05 目录数据

- qwen3_dataset_quality.json：11/18 从 DL 同源数据恢复的 Qwen3-8B 历史评分，包含逐基准/划分样本量、原文件哈希和缺失维度。尺度为 0..1 的历史二元成功比例，说明见 ../../docs/QWEN_DATASET_QUALITY.md。

- lmspeed.snapshot.json：八个分类页直接读取后的所选型号摘要；含评级、评分日期、来源和原始 HTML 哈希，不包含全站复制品。
- TaskPlan.user_request.json：本次用户真实任务原文，人工 DIRECT 标签，只用来演示契约消费，不声称是 LY 模型输出。
- CandidateMatrix.json：7 个真实型号的可执行筛选结果；调用未验证，所以全部明确排除。
- CandidateMatrix.theoretical.json 按任务展示可比较的型号、质量状态、证据缺项、目录窗口和单价。当前真实任务有 6 个待定候选、1 个排除、0 个完全达标。生成命令见 [理论候选矩阵](../../docs/REAL_CATALOG.md#理论候选矩阵)。
- offline_quality_report.json：独立公开质量核查，不做 API 请求，不把离线分数当线上可执行或逐题回放证据。
- verification.txt / validation.json：本轮实际回归日志与真实配置摘要、哈希；包含既有 Mock 回归测试，但不据此声称真实调用成功。

来源细节、价格条件、尺度与门槛见 ../../docs/REAL_CATALOG.md。旧 synthetic/fixtures 不参与这里的真实目录生成。

仓库根执行 `python -B -m yjr.verify_real_catalog` 重现离线证据校验与回归测试。
