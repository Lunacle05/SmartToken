# Streamlit 任务和模型审阅

在仓库根目录安装 `yjr/requirements-ui.txt`，然后运行以下命令。

```powershell
python -B -m streamlit run yjr/app/review.py --browser.gatherUsageStats=false
```

页面默认读取 LY 保存的三步 TaskPlan。上传模式接受新的 TaskPlan 和可选的 RunRequest。侧栏可以附上同一请求的 CandidateMatrix、Model Catalog、PredictionMatrix 和 OptimizationDecision。使用不同目录的矩阵时请一并上传对应的 Model Catalog。页面展示预测金额、Direct/Split 完整费用和选择理由。缺少预测时显示待提供。

理论模型比较读取仓库内的真实目录快照。页面可以分别查看各子任务的证据缺项、参考评分和单位费率。默认示例和上传模式均在本地读取和比较数据。

旧入口 `python -m streamlit run yjr/app/demo.py --browser.gatherUsageStats=false` 可编辑 Mock DAG，复现环、无效 JSON 和输入表单的回归场景。
