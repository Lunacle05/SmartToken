# 三路径功能验收 · 2026-11-20

服务器：用户授权的 AutoDL 项目 `/root/autodl-tmp/smarttoken`。
完整输出与部署前代码备份保存在 `outputs/syh-routes-20261120/`。

- `summary.json`：最终实际网关验收；严格质量模式、ML 复核 422、Basic 鉴权 401、Mock 三路径、零模型执行、运行账本文件大小未变化。
- `strict-real-preview.json`：真实 ML / DL 服务和当前可调用模型池的预览；质量门槛未齐全，实际可行路径为零。候选筛选的 QUALITY_UNKNOWN 原因保留。
- `ml-review.json`：真实 ML 需要复核的请求继续阻断。
- `mock-three-routes.json`：两种 Mock 模型计算出的前三条模型分配，明确标注 Mock，不是线上三条真实模型效果。
- `python-tests.txt`：AutoDL 最终完整 SYH 107 项通过。含 90 组独立穷举的前三名核对。
- `frontend-tests.txt`：AutoDL 前端五组完整测试通过；随后候选淘汰原因显示的小修正另重跑 `frontend/tests/routes.mjs` 通过。

本地 Python 3.11 完整 107 项同样通过；浏览器实际点击验证三张 Mock 卡片、模型功能/依赖/费用及输入变更后旧结果失效。线上预览没有绕过质量门槛，也未调用执行模型。

当前限制和网页使用方式见 [TOP_THREE_ROUTES](../TOP_THREE_ROUTES.md)。指定备选路径的执行仍待选择协议，原 LLC 单模型按钮没有改为点击卡片执行。
