# 恢复 Runtime Assets 分卷

1. 保持以下文件在同一目录：

   - `SmartToken_Course_Runtime_Assets.part01` 及后续分片
   - `SmartToken_Course_Runtime_Assets_single.zip`（可选，恢复脚本会重建）

2. 在项目根目录运行：

   ```powershell
  .\scripts\restore_runtime_assets.ps1 -Destination .
   ```

  必须先解压 `SmartToken_Course_Source.zip`，并把 12 个分卷放到解压后项目的 `dist/` 目录中，再在项目根目录执行上面的命令。

3. 脚本会把所有 `.partXX` 分片按顺序拼接成 `SmartToken_Course_Runtime_Assets.zip`，然后用 PowerShell 解压。

4. 解压完成后可运行：

   ```powershell
   .\scripts\check_environment.ps1
   ```

   确认 LY Encoder、LLC Encoder 和 Qwen tokenizer 都已就位。
