# Read-only check for a fresh SmartToken checkout. Does not install anything.
[CmdletBinding()]
param([switch]$RequireRuntimeAssets)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$checks = [ordered]@{
    'Python venv (.venv/Scripts/python.exe)' = (Test-Path (Join-Path $root '.venv\Scripts\python.exe') -PathType Leaf)
    'Unified Python requirements' = (Test-Path (Join-Path $root 'requirements.txt') -PathType Leaf)
    'LLC runtime dependency manifest' = (Test-Path (Join-Path $root 'llc\requirements-recommendation.txt') -PathType Leaf)
    'LY requirements' = (Test-Path (Join-Path $root 'ly\requirements.txt') -PathType Leaf)
    'SYH requirements' = (Test-Path (Join-Path $root 'syh\requirements.txt') -PathType Leaf)
    'YJR UI requirements' = (Test-Path (Join-Path $root 'yjr\requirements-ui.txt') -PathType Leaf)
    'Node command' = [bool](Get-Command node -ErrorAction SilentlyContinue)
    'npm command' = [bool](Get-Command npm.cmd -ErrorAction SilentlyContinue)
    'LLC front-end package.json' = (Test-Path (Join-Path $root 'llc\frontend\package.json') -PathType Leaf)
    'LLC gateway package.json' = (Test-Path (Join-Path $root 'llc\llm\package.json') -PathType Leaf)
    'LLC front-end lockfile' = (Test-Path (Join-Path $root 'llc\frontend\package-lock.json') -PathType Leaf)
    'LLC gateway lockfile' = (Test-Path (Join-Path $root 'llc\llm\package-lock.json') -PathType Leaf)
    'YJR frozen candidate fixture' = (Test-Path (Join-Path $root 'yjr\scripts\verify_candidate_fixture.py') -PathType Leaf)
    'Source verification script' = (Test-Path (Join-Path $root 'scripts\verify_planning_v58.ps1') -PathType Leaf)
}

$runtime = [ordered]@{
    'LY classifier weights' = 'ly\data\models\task_classifier\sentence_transformer_active_learning_targeted_v1\embedding_model\model.safetensors'
    'LLC encoder weights' = 'llc\artifacts\encoder\model.safetensors'
    'LLC Qwen tokenizer' = 'llc\artifacts\qwen-tokenizer\tokenizer.json'
    'LLC label predictor' = 'llc\artifacts\token_predictor\labels\model.pt'
    'LLC no-label predictor' = 'llc\artifacts\token_predictor\no-labels\model.pt'
    'SYH offline bundle' = 'syh\data\offline\bundle.json'
}
Write-Host "SmartToken checkout: $root" -ForegroundColor Cyan
foreach ($entry in $checks.GetEnumerator()) {
    $state = if ($entry.Value) { 'OK     ' } else { 'MISSING' }
    Write-Host "$state  $($entry.Key)"
}
Write-Host ''
Write-Host 'Private/local runtime assets (not expected in GitHub):' -ForegroundColor Cyan
$runtimeMissing = 0
foreach ($entry in $runtime.GetEnumerator()) {
    $found = Test-Path (Join-Path $root $entry.Value) -PathType Leaf
    if (-not $found) { $runtimeMissing++ }
    $state = if ($found) { 'PRESENT' } else { 'NEEDED ' }
    Write-Host "$state  $($entry.Key)"
}
$py = Join-Path $root '.venv\Scripts\python.exe'
if (Test-Path -LiteralPath $py -PathType Leaf) {
    & $py --version
    & $py -m pip --version
}
$critical = @('Python venv (.venv/Scripts/python.exe)', 'Unified Python requirements', 'LLC runtime dependency manifest', 'LY requirements', 'SYH requirements', 'YJR UI requirements', 'Node command', 'npm command', 'LLC front-end package.json', 'LLC gateway package.json', 'Source verification script')
$missingCritical = @($critical | Where-Object { -not $checks[$_] })
if ($missingCritical.Count -gt 0) {
    throw "Missing $($missingCritical.Count) core environment item(s); run scripts/setup_github_environment.ps1 after applying the kit."
}
if ($RequireRuntimeAssets -and $runtimeMissing -gt 0) {
    throw "$runtimeMissing private runtime asset(s) are not present. Obtain them from an authorized teammate; do not fake weight files."
}
Write-Host 'Core checkout checks passed. Run source verification separately.' -ForegroundColor Green
