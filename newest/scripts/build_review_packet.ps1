$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$output = Join-Path $root "review\SMARTTOKEN_REVIEW_PACKET.zip"

if (Test-Path -LiteralPath $output) {
    Remove-Item -LiteralPath $output -Force
}

zip.exe -r -q $output `
    (Join-Path $root "review\SMARTTOKEN_COURSE_INTEGRATION_REPORT.md") `
    (Join-Path $root "review\SMARTTOKEN_COURSE_INTEGRATION_REPORT.json") `
    (Join-Path $root "review\SMARTTOKEN_CODE_CHANGES.patch") `
    (Join-Path $root "review\evidence")

if ($LASTEXITCODE -ne 0) {
    throw "zip.exe failed with exit code $LASTEXITCODE"
}

$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $output).Hash.ToLower()
Write-Output "Review packet: $output"
Write-Output "SHA256: $hash"
