# SmartSpace V5.1 — 6007 网关 405 修复

## 为什么运行记录没有出现

浏览器返回 `PUT /api/task-records -> 405 {"error":"Method not allowed"}`。V4 网关没有这个接口；V5 网关中本来已有 `PUT /api/task-records` 和 `GET /api/task-records`。因此这个 405 的直接含义是：**当前响应请求的 Node 网关不支持记录写入**。最可能是 6007 仍由旧进程提供服务，或者本地的 `llc/llm/server/index.js` 未正确更新；不能仅凭截图分辨两者。

它**不是** LY 模型拆分质量、SYH 路线选择或浏览器页面字体的问题。此前 V5 启动脚本只检查某个 URL 是否返回 200，没有严格拒绝已占用的旧端口，这会造成「启动成功但 6007 仍是旧服务」的假象。

## 本补丁改动

- `llc/llm/server/index.js`：保留 V5 记录读写接口，并在 `/api/integration/status` 中增加可核验标识 `gateway_build: unified-v5.1`、`task_record_journal_api: v1`。
- `llc/llm/server/task-record-journal.js`：随补丁再次提供 V5 的实际服务端记录实现，避免本地缺失依赖。
- `scripts/start_course_mock.ps1`：启动前检查 6007、8101、8200、8202 是否已被占用；如仍有监听进程，会打印 PID 和命令行并**安全退出，不会盲目杀掉进程**。启动成功后必须核对网关能力标识，防止用旧服务冒充新服务。
- `llc/frontend/js/core/store.js`：恢复服务后，将此前因 405 留在**同一个浏览器和相同站点地址**的合法本地任务报告自动补同步到服务端；若服务端已有更新版本则以更新版本为准。
- `llc/frontend/js/pages/reports-page.js`：同步错误时，顶部状态直接显示 `同步失败 · HTTP 405`，而不是含糊地只显示「本机记录」。
- `llc/frontend/tests/task-journal.mjs`、`journal-recovery.mjs`、`package.json`：验证网关版本、记录的写入/重启后恢复、405 后补同步，以及不覆盖服务端较新版本。

## Windows 安装与核验（以 V5 为基线）

1. **不要清除浏览器网站数据，也不要删除旧报告。** 如存在 `llc/frontend/.smartspace-data/task-records.json`，建议先备份该文件。
2. 将 `SmartToken_V51_Task_Record_405_Hotfix.zip` 解压至 `C:\Users\Lucinda\SmartToken_Course_Run` 项目根目录，保留解压目录结构并覆盖同名代码文件。本补丁不包含 LY/YJR 权重或整个四人仓库。
3. 从**正确的项目目录**重新启动：

   ```powershell
   cd "$env:USERPROFILE\SmartToken_Course_Run"
   .\scripts\stop_services.ps1
   .\scripts\start_course_mock.ps1
   ```

4. 如果新启动脚本提示端口被占用，不要重复启动，也不要直接结束所有 Node/Python 进程。它会列出占用端口的 PID 和命令行；确认具体 SmartToken 进程身份后，只停止对应旧进程，再启动。
5. 使用本次启动打印的访问密码登录 `http://127.0.0.1:6007/index.html`，按 `Ctrl + Shift + R`。在浏览器 F12 → 控制台运行：

   ```js
   fetch('/api/integration/status').then(r=>r.json()).then(console.log)
   ```

   必须看到 `gateway_build: "unified-v5.1"` 和 `task_record_journal_api: "v1"`。
6. 无副作用地验证写入接口已注册（`{}` 会被合法地拒绝，**不会生成任何记录**）：

   ```js
   fetch('/api/task-records',{
     method:'PUT',headers:{'Content-Type':'application/json'},body:'{}'
   }).then(async r=>console.log(r.status,await r.text()))
   ```

   **预期为 HTTP 400**，报 `invalid report snapshot`。若仍是 **405**，网关依旧不对；如果是 **401**，需先使用有效访问密码登录。
7. 打开「运行记录与报告」。已保存在当前浏览器 `localStorage` 中、符合报告协议的分析/执行记录会尝试补同步，状态应变成「已同步」。同一浏览器中的旧对话不会因本补丁被删除。

## 测试与限制

- `llc/frontend` 下执行 `npm test`：通过（包含真实 Node HTTP 记录 API 和 405 恢复专项测试）。
- Linux 中执行了 Node 相关的集成/回归测试；**没有在你的 Windows PowerShell 或四个真实本机服务上验证启动成功**。
- 本补丁修的是 **405 / 记录写入 / 启动版本错配**。它**不会**自动解决另一张截图中「订单任务为何最后全部 Direct」的问题，后者还需要 LY TaskPlan 与 SYH `/api/v1/routes` 实际返回数据确认。
- 本地自动补传的范围是仍保留在**同一浏览器的同一 origin**（例如 `http://127.0.0.1:6007`）中的合法报告。若浏览器历史或网站存储已经被清除，就无法凭空恢复那部分记录。
