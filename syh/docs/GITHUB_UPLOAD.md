# 通过终端同步 SYH 代码

已使用现有 GitHub 登录克隆真实仓库，后续直接在 syh/ 开发。
代码所在目录：C:/Users/26357/Documents/Codex/SmartToken。

从仓库根目录执行（也可让开发助手执行）：

```powershell
git status --short
git -c http.proxy=http://127.0.0.1:12808 pull --ff-only
# 修改 syh/ 并运行测试后：
git add -- syh
git diff --cached --stat
git commit -m "Describe SYH changes"
git -c http.proxy=http://127.0.0.1:12808 push origin main
```

12808 是本机此次已验证的系统代理端口；代理关闭或端口变更时，使用当前网络设置，其他组员无需照搬。
GitHub 认证交给 Git Credential Manager，不在仓库或命令中保存令牌。
若远程已有新提交，先正常拉取和解决冲突，不使用强制推送。
所有 SYH 文件放在现有小写 syh/ 中；最新提交可在 GitHub syh 目录或 git log 中查看。
