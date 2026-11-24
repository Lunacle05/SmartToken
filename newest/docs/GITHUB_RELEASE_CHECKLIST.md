# 上传 GitHub 之前的最终检查

## A. 不重排主代码目录

- [ ] 保留当前 `ly/`、`yjr/`、`llc/`、`syh/`、`scripts/` 原相对路径，不因“整理”破坏 Python import、Web 静态目录或 PowerShell 启动脚本。
- [ ] 将本套文件复制到**本机最新的 SmartToken_Course_Run 项目根目录**；先备份旧 `README.md`，有已有 `.gitignore` 时只合并，不粗暴覆盖。
- [ ] 历史 UI `demo.html` / `real.html` 是兼容跳转，README 不再作为主入口推荐。

## B. 代码与依赖

- [ ] Python 3.12 / Node 20+；新同学能执行 `scripts/check_environment.ps1` 并理解缺的运行资产。
- [ ] README 里声明 `planning_only` 不调用模型，Mock 不是 Provider 答案。
- [ ] `npm test`、`scripts/verify_planning_v58.ps1` 通过（保存完整日志）；验证脚本不代表真实运行服务 E2E。
- [ ] `examples/three_strategy_demo.py` 离线返回三种不同模型，并标注 synthetic；普通网页 Prompt 不要求强制区分。

## C. 隐私、许可证与敏感信息（必须人工审核）

- [ ] **轮换之前出现在共享终端日志中的 LY API Key**，并排查旧聊天/截图/终端录屏是否暴露密码。
- [ ] 不提交 `.env`、API Key、访问密码、SSH 私钥、数据库、用户记录、隐藏模型权重、Token Predictor 参数、个人路径或敏感样例数据。
- [ ] 逐项审核 `yjr/data/catalog` 官方证据快照、`ly/experiments`、`syh/docs` 的重分发许可与隐私。不能因为 JSON 是纯文本就认为可以公开。
- [ ] 决定公开/私有仓库及 LICENSE；本套文件**没有擅自添加开源许可证**。
- [ ] 先用 `git status` 检查，再用 `python scripts/audit_github_publication.py` 扫描**已暂存文件**；扫描不能代替人工审查。

## D. 推荐的本机操作顺序（PowerShell）

```powershell
cd "$env:USERPROFILE\SmartToken_Course_Run"
git init

# 首先只暂存审核过的团队文档和演示文件
git add README.md CONTRIBUTING.md .gitignore .env.example docs/TEAM_QUICKSTART.md docs/ARCHITECTURE.md docs/DEMO_THREE_STRATEGIES.md docs/GITHUB_RELEASE_CHECKLIST.md docs/PROJECT_STATUS.md examples/three_strategy_demo.py examples/business_analysis_prompt_zh.txt examples/benchmark_friendly_prompt_zh.txt scripts/audit_github_publication.py .github/pull_request_template.md

# 将代码目录加入暂存前，先确认数据与许可；分批加入，不要 blind git add -f
git add ly yjr llc syh scripts

# 只读审计 Git 暂存区（没有预先安装虚拟环境可使用 py -3.12）
py -3.12 scripts\audit_github_publication.py

# 人工审核：核对敏感数据、截图、文件名单、许可证
git diff --cached --stat
git diff --cached --name-only

git commit -m "docs: prepare SmartToken team onboarding and reproducible demo"
```

如果审计报错，使用 `git restore --staged "PATH_TO_FILE"`（将 `PATH_TO_FILE` 替换为实际相对路径）取消暂存，必要时彻底清理历史。**不要为了通过扫描而关闭安全检查。** 若不确定部分数据是否可以公开，先只上传经审核的源码并保持仓库私有。
之后在 GitHub 建立**空的私有仓库**（不要预先自动生成另一套 README），再按该仓库显示的远程地址执行：

```powershell
git branch -M main
git remote add origin "https://github.com/YOUR_ORG/YOUR_REPO.git"
git push -u origin main
```

请替换远程地址，并根据团队权限完成 GitHub 验证。不要把访问令牌写进命令历史或 README。

## E. 公开前最后确认

- [ ] 用其他组员电脑重新 `git clone`，获取合法运行资产，试启动网页 `127.0.0.1:6007`。
- [ ] Direct/Split、DAG、Token、Top 3、最终方案报告、三策略对比、中文/English 及 MD/PDF 可用。
- [ ] 演示说明中保留“合成测试 ≠ 真实模型评测”的标识。
- [ ] 若公开，请确认没有用户可识别信息/私有 Provider 密钥；先做安全审查再切换仓库可见性。
