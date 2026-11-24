# 团队协作约定

## Git 分支与合并

- `main` 保持可启动且有可复现验证记录，所有功能通过 Pull Request 合入。
- 分模块分支建议：`feature/ly-*`、`feature/yjr-*`、`feature/llc-*`、`feature/syh-*`、`docs/*`。
- 修改跨模块 API 或 V1 请求/响应 Schema 时，先在 PR 中明确字段变化，并同步前端和集成测试。
- 不要提交本地 API Key、密码、`.venv`、数据库、报告数据、模型权重或未经许可的数据集。

## PR 说明至少包括

1. 修改目的与受影响模块；
2. 是否改变 `planning_only` / `COURSE_MOCK` / 实际执行语义；
3. 请求/返回字段与向后兼容；
4. 测试命令和完整结果（说明跳过项）；
5. 是否新增证据来源，核对版本、协议、日期、授权；
6. 截图（前端改动时）与手动验收记录。

## 本地提交前

```powershell
cd llc\frontend
npm test
cd ..\..
.\scripts\verify_planning_v58.ps1
.\.venv\Scripts\python.exe examples\three_strategy_demo.py
```

GitHub 暂不附加默认 LICENSE；由团队负责人决定是否公开、授权条款和第三方数据处置。请勿上传历史私有实验日志或含真实用户数据的截图。
