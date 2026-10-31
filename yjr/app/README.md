# Streamlit Mock 演示

仓库根执行 `python -m streamlit run yjr/app/demo.py --browser.gatherUsageStats=false`。依赖见 yjr/requirements-ui.txt。页面可编辑 TaskPlan JSON，选择 DIRECT/T1/T2，查看标签、依赖和输入引用；修改为环或无效 JSON 时显示错误。

AppTest 自动覆盖选择 T2、输入循环依赖、JSON 解析失败，不发起外部 API。
