# SmartToken LY — Data A 全池稀缺三维补充与审查报告（2026-11-16）

## 本轮语言标准（用户已确认）
- 中文、英文、中文↔英文的使用/翻译本身：`multilingual=0`（没有其他独立理由时）。
- 西班牙语、法语、日语、德语、韩语、阿拉伯语、俄语等**非中英语言**，无论输出该语言、将中文/英文翻译到该语言，还是理解该语言再翻译成中/英文，`multilingual=1`。
- 提到某种语言文化但不需要理解/输出该语言，不因此打 multilingual。

## 全池真实分布
- 原始池 **17,548** 条，合并外部 BFCL 400 + 法语 XNLI 500 后 **18,448** 条，并非超过 20,000 条。
- 原始弱标签正例：`multimodal=1853`，`multilingual=58`，`agents=0`。
- 合并后弱标签正例：`multimodal=1853`，`multilingual=558`，`agents=400`。
- **这不是 400 个可靠 Agents 正例**：400 条 BFCL 中包含大量简单计算和知识题，函数调用基准来源不代表当前任务真的要用工具。

## 本次实际数据交付
- 多语言：**646** 条候选（500 条法语 XNLI + 58 条原池弱标签 + 新发现的 22 条待复核翻译请求 + **66 条从 `dataA_reviewed.parquet` 人工复核记录找回的漏标正例**；按 sample_id 去重）。其中 450 条组成平衡的优先复核子集。所有标签仍需 LY/YJR 审核才能成为 Gold。
- 多模态：**1865** 条审查候选（含 **12 条从 `dataA_reviewed.parquet` 找回的旧正例**；其中部分根据新规范建议标 0 或待判）；另提取 600 条分层审查（MathVista 250、Geometry3K 250、视频 100）。原池的 **1853 条弱正例全部只有合成的视觉描述**，没有真实图像/视频 payload；新增的人工复核样本按实际媒体可用性单独记录。原池该批应标记 `media_input_missing=1`，不能用于证明模型真的看图/看视频。历史视频描述 JSON 的多模态特殊裁定仅限该样本组。
- Agents：**416** 条审查候选（BFCL 原来的 400 条 + 少量 Data A 已复核或当前时间/天气候选），按用户任务需要而不是 BFCL 来源重新裁定。BFCL 严格分析中：**172 建议正例、59 待人工仲裁、169 建议反例**；另有独立 Data A 修订建议。
- 所有候选均来自用户上传的原始 Prompt；没有改写和复制凑数。源重复文本单独记录并提示去重。

## 关键例子
- `Calculate the area of a circle with radius 5`：源 BFCL agents=1，按 V0.5.1 **建议 Agents=0, Math=1**。
- `Book a hotel room ...`：要求真实预订操作，**建议 Agents=1**。
- `Translate ... into Spanish`：以前因 Data A pending 未进入 multilingual=1，本次提取作 **Multilingual=1 待人工复核**。
- `Image Description ... <image> Find x`：图像意图存在，**可以保留 Multimodal 候选=1，但没有真实像素，不能声称视觉模型真实看图成功**。
- `Task: Identify verb from video descriptions`：遵循团队原 v0.4 **该批视频描述 JSON 专项裁定**；不同于“任何含视频词语都必为 Multimodal”。

## 文件组织
- `14_tools/` 为可复现提取脚本及当前数据使用的最小 Parquet 读取器（依赖 Python thrift + 本地 libsnappy）；原始数据必须另行放在 `SMARTTOKEN_DATAA_DIR`。运行 `python 14_tools/extract_rare3.py`。
- `01` 全部多语言 + 待复核漏标；`02` 全部多模态；`03` BFCL+原数据 Agents 严格重判；`04` Agents 正例建议（不是 Gold）；`05` 原始漏标多语言；`06` BFCL 虚假 Agents 正例（负样本）；`07` 多模态分层 600；`08` 多语言分层 450；`09` 全量审计索引；`11` 详细统计；`12` 自检脚本；`13` Excel 双人审核工作簿。

## 严格限制
1. **所有原始八维标签保存在 `original_*` 列**；新增建议只在 `proposed_target_label`，没有覆盖原 Parquet。
2. 标签 `suggestion_status` 区分建议正例/建议反例/不确定。所有字段 `adjudication_status=PENDING_LY_YJR`；**不是独立人工 Gold**。
3. **源训练/验证/测试 `origin_split` 不变**；外部数据目前是 `external`，不能当作现有模型从未见过的盲测集。必须基于 `group_id` 防重复和泄漏。
4. 多模态源 1853 全部为**合成文本替代视觉资料**。可用于任务意图分类的候选审核，却不能用于真实多模态执行验收。
5. 不能为了“凑出几百条”把 BFCL 普通数学题叫 Agents。真实合格正例数量需要 LY+YJR 逐条审核，无法从原始 17,548 条中凭空证明数百个 Agents 正例。
6. 旧 Rule/Shadow/F1、人工未仲裁的标签不得写成最新正式 Gold 模型准确率；没有运行四模型新推理。

## 建议下一步
1. LY 和 YJR 优先审核 `04` + `05` + `06`，确认语义边界；再审核各自的平衡 450/600 集（需要更多可以审全量）。
2. 用工作簿 `13` 双人独立填写建议最终标签，分歧由第三方仲裁；`adjudicated_label` 冻结前不可当 Gold。
3. **训练增强**可以利用经确认的 `origin_split=train` 和外部单独划分的源样本；不得把原 `test` 倒灌训练。
4. **四后端比较**必须挑从未训练或调参使用、与原数据无近重复的独立 Gold，记录每维 Support 和 F1。若暂时只有现有池，最多做诊断评测，报告数据泄漏不确定性。
