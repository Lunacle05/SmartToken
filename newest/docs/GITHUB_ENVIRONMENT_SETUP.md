# SmartToken · 新成员从 GitHub 克隆后的环境安装

> 适用平台：Windows PowerShell、Python 3.12、Node.js 20+。本指南只处理依赖与本地环境，**不会生成或复制不属于仓库的模型权重和用户数据**。

## 1. 先分清三类文件

| 类型 | GitHub 是否包含 | 新成员怎么获得 |
|---|---|---|
| 正式 LY/YJR/LLC/SYH 源码、配置与测试 | 是（审核后） | `git clone` |
| Python `.venv/` 与 Node `node_modules/` | 否 | 本机一键创建/安装 |
| 大模型权重、LY 分类器、LLC Encoder/Tokenizer/Predictor、私有密钥 | 通常否 | 由项目负责人合规提供并校验哈希 |

`LICENSE` 取决于团队授权选择，不影响本机运行；根目录不需要额外添加 `pyproject.toml`。这份整理包新增根目录 `requirements.txt`，集中引用**已有模块维护的依赖文件**，不复制系统 Python 的全部包。

## 2. 一键初始化

在仓库根目录运行：

```powershell
py -3.12 --version
node --version
.\scripts\setup_github_environment.ps1
```

脚本将：检查 LY/YJR/LLC/SYH 的依赖清单，创建当前仓库 `.venv`（如尚不存在），安装 Python 包、检查 `pip check`，随后安装 `llc/frontend` 与 `llc/llm` 的 npm 依赖。已有 `package-lock.json` 时使用 `npm ci`；否则运行 `npm install` 并生成锁文件。它不会修改模型配置，不会运行实际模型，不会自动开启服务。

如果你已经执行过 `npm install`，可以只安装 Python 环境：

```powershell
.\scripts\setup_github_environment.ps1 -SkipNode
```

如果只是想创建 Python 虚拟环境（当前报错的直接原因）：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe --version
```

## 3. 验证

```powershell
.\scripts\check_github_environment.ps1
.\scripts\verify_planning_v58.ps1
```

第一项检查基础环境，并单独报告项目所需、**但 GitHub 一般不包含**的运行权重。第二项运行 YJR/SYH/LLC 源码测试，不是 Windows 真实服务端到端验证。可用 `.\scripts\check_github_environment.ps1 -RequireRuntimeAssets` 严格检查运行资产是否准备齐全。

需要本地实际开启工作台时，先确认私有运行资产合法恢复，再执行：

```powershell
.\scripts\start_course_mock.ps1
```

打开 `http://127.0.0.1:6007/`。关闭时使用 `scripts/stop_services.ps1`，不要直接 `taskkill` 所有 Python/Node 进程。

## 4. 常见故障

| 报错 | 含义 | 处理 |
|---|---|---|
| `Missing .venv Python` | 新克隆目录没有 Python venv | 运行一键初始化或 `py -3.12 -m venv .venv` |
| `No module named pytest` | venv 中未安装测试依赖 | 在项目根目录运行环境初始化，不要装到系统 Python |
| `No module named pip` | 新 venv 的 pip 缺失 | ` .\.venv\Scripts\python.exe -m ensurepip --upgrade` |
| `Could not find a version that satisfies the requirement ...` | 依赖版本、Python 架构、索引或网络不兼容 | 保存**第一条** pip 错误，不要随意改原训练权重对应的依赖版本 |
| `YJR immutable fixture ... failed` | 研究冻结证据/哈希文件丢失或版本不一致 | 恢复正确的、可公开的证据文件，不要改 hash 来跳过校验 |
| `Encoder / Predictor / tokenizer missing` | 本地私有权重未恢复 | 向负责人获取受许可文件和校验值，不要将权重提交 GitHub |
| `SmartToken ports are already in use` | 旧服务占用 6007/8101/8200/8202 | 使用现有停止脚本及 PID/命令行检查，确认后重启 |

## 5. GitHub 提交范围

**应提交**：`requirements.txt`、`scripts/setup_github_environment.ps1`、`scripts/check_github_environment.ps1`、文档、npm 的 `package-lock.json`（若依赖检查通过）、原有模块依赖清单、源码与测试。

**不应提交**：`.venv/`、`node_modules/`、`.env`、API Key、运行日志、个人数据、未获授权的模型权重和压缩包。项目现有 `.gitignore` 已处理主要目录，仍需检查 `git diff --cached` 和运行安全审计脚本。

## 6. 限制与诚实验收

这些脚本基于此前上传的 SmartToken 真实工程结构与依赖文件制作；**目前没有取得你 `newest` 目录的完整源码，也没有在你的 Windows 上实际执行 pip 安装和服务启动**。因此不能声称所有 Python 包及模型权重已经验证齐备。遇到新的 pip 或验证错误，应根据第一条失败信息检查，不能静默跳过。
