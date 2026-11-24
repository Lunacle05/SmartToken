$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$output = Join-Path $root "dist\SmartToken_Course_Source.zip"
$hashFile = Join-Path $root "dist\SmartToken_Course_Source.zip.sha256"

New-Item -ItemType Directory -Force -Path (Join-Path $root "dist") | Out-Null
if (Test-Path -LiteralPath $output) {
    Remove-Item -LiteralPath $output -Force
}

$excludes = @(
    ".venv/*",
    ".pytest_cache/*",
    "workspace/*",
    "dist/*",
    "review/*",
    "node_modules/*",
    "__pycache__/*",
    "*.pyc",
    "*.pyo",
    "*.log",
    "*.sqlite3",
    "*.sqlite",
    ".DS_Store",
    "Thumbs.db",
    "ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model/*",
    "llc/artifacts/encoder/*",
    "llc/artifacts/qwen-tokenizer/*",
    "patch_verify_test/*",
    "runtime_restore_path_test/*"
)

$arguments = @("-r", "-q", $output, ".")
foreach ($exclude in $excludes) {
    $arguments += @("-x", $exclude)
}

& zip.exe @arguments
if ($LASTEXITCODE -ne 0) {
    throw "zip.exe failed with exit code $LASTEXITCODE"
}

$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $output).Hash.ToLower()
"$hash  SmartToken_Course_Source.zip" | Set-Content -LiteralPath $hashFile -Encoding ASCII
Write-Output "Source ZIP: $output"
Write-Output "SHA256: $hash"
