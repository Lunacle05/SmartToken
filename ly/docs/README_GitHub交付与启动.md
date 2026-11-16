# GitHub 交付边界与快速验收

## 请上传哪个压缩包？

**推荐：`SmartToken_LY_GITHUB_ONLY_20261116.zip`。** 它的根目录直接是 `ly/`，只把其内容覆盖/合并到现有仓库根目录的 `ly/`，不要新建 `ly/ly/`。

完整的 `SmartToken-main` 预览包用于本地试运行和对照，其他成员目录未修改。**不要将整仓预览当作可覆盖其他成员代码的提交**。

## 运行顺序（必须从 SmartToken-main 仓库根目录）

1. 创建 Python 3.12 环境，安装 `pip install -r ly/requirements.txt`（尽量与历史模型推理环境版本一致）。
2. 将原始 `model.safetensors` 放入 `ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/`。
3. `python ly/scripts/preflight_delivery.py --strict-runtime`：期望 `run_ready=true`。如哈希错或缺文件，停止。
4. `python -m pytest -q ly/tests/test_final_delivery.py ly/tests/test_frozen_assets_preservation.py ly/tests/test_merged_bridge.py ly/tests/test_adapter.py ly/tests/test_task_decomposer.py`。
5. `python ly/scripts/serve.py --backend v5 --splitter rule --host 127.0.0.1 --port 8101`。
6. `GET http://127.0.0.1:8101/health`，确认 `backend=v5`。
7. LLC 网关配置 `ML_PLAN_SERVICE_URL=http://127.0.0.1:8101/plans`，再测试一个 `POST /plans`。

开启 Candidate C 研究演示服务（不影响 V5 默认行为）：

```bash
python ly/scripts/serve.py --backend candidate_c --allow-research-backend --splitter rule --port 8102
```

Best8 / Hybrid-H1 使用经确认的 V14 重建 SPM 路线，但仍属研究后端：

```bash
python ly/scripts/serve.py --backend best8 --allow-research-backend --acknowledge-research --splitter rule --port 8103
python ly/scripts/serve.py --backend hybrid_h1 --allow-research-backend --acknowledge-research --splitter rule --port 8104
```

命令是各自独立端口示例，服务能否成功启动取决于**原始 Encoder 大权重、推理依赖与运行机器资源**。没有大权重时应显式失败，不会生成假模型预测。

## 本次实际验收的范围

- 原始 V5、Candidate C、Candidate B、Best8 Head Bank、V14 SPM、原始 FastTokenizer SHA256 检查通过。
- 40 项本地定向 Python 测试通过（无需大模型）；包括原生 SPM 路径的合成数据流验证、TaskPlan 和 LLC 适配。
- 冻结研究预测与 v0.5.1 Gold 的 Macro-F1 已离线独立重算，见 `README_八维评估结果.md`。这是**SPM 修复前**预测，不能当作新修复后的分数。
- 原始大模型 `model.safetensors` 不在 ZIP 中，因此**本环境未完成真实四模型新文本推理和真实跨组 Provider 联调**。

## GitHub 上传只改 LY

1. 在 Git 分支里仅从交付 ZIP 复制 `ly/`；不要复制其余组员目录。
2. `git status --short` 检查仅出现 `ly/` 路径。**如果 Git 检查发现其他组员目录变化，停止提交。**
3. 对原始大 Encoder 权重使用 Git LFS，或团队独立分发。仓库大文件分发策略见 `README_权重与Encoder.md`。
4. 不把任何私有 Research Test Gold 文件、原始对话隐私数据、运行日志作为团队发布成果。
5. 不要用合并工程成功来宣布 Macro-F1 达到0.85。

## 公开仓库数据保护检查

本地交付 ZIP 依旧保留历史评估资料以便恢复项目；**其中旧 Gold 与历史研究样本不应在未经授权的情况下公开**。`ly/.gitignore` 已默认排除 `data/eval/gold_independent/` 和历史 `active_learning_gold_v4_4000.csv`；如它们在旧 Git 历史中已被跟踪，`.gitignore` 不会自动取消跟踪，请在提交前检查 `git ls-files ly/data/eval/gold_independent` 并按团队隐私规则处理。当前 v0.5.1 48 条 Research Test 的逐行 Gold 未放进本次 GitHub 交付，目录只有聚合指标。
