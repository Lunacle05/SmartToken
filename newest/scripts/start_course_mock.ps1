$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = if ($env:SMARTTOKEN_PYTHON) { $env:SMARTTOKEN_PYTHON } else { Join-Path $root ".venv\Scripts\python.exe" }
$node = if ($env:SMARTTOKEN_NODE) { $env:SMARTTOKEN_NODE } else { "node" }

function Wait-HttpOk {
    param(
        [Parameter(Mandatory = $true)][string]$Uri,
        [hashtable]$Headers = @{},
        [int]$TimeoutSec = 300
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    do {
        try {
            $response = Invoke-WebRequest -Uri $Uri -Headers $Headers -UseBasicParsing -TimeoutSec 5
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) {
                return $true
            }
        } catch {
        }
        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $deadline)
    return $false
}

function Get-ListeningPid {
    param([Parameter(Mandatory = $true)][int]$Port)
    $line = netstat -ano | Select-String ":$Port\s" | Select-Object -First 1
    if ($line -and $line.Line -match "LISTENING\s+(\d+)$") {
        return [int]$Matches[1]
    }
    return $null
}

# Strict preflight: do not report old listeners as newly started services.
$requiredPorts = @(6007, 8101, 8200, 8202)
$occupied = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
  Where-Object { $requiredPorts -contains $_.LocalPort } |
  Select-Object -Unique LocalPort, OwningProcess)
if ($occupied.Count -gt 0) {
  $details = $occupied | ForEach-Object {
    $pidOfListener = [int]$_.OwningProcess
    $processInfo = Get-CimInstance Win32_Process -Filter "ProcessId=$pidOfListener" -ErrorAction SilentlyContinue
    "port=$($_.LocalPort) pid=$pidOfListener process=$($processInfo.Name) command=$($processInfo.CommandLine)"
  }
  throw ("SmartToken ports are already in use. Stop only identified SmartToken services first; no process was terminated. `n" + ($details -join "`n"))
}

$gatewayFile = Join-Path $root 'llc\llm\server\index.js'
$journalFile = Join-Path $root 'llc\llm\server\task-record-journal.js'
if (-not (Test-Path -LiteralPath $gatewayFile) -or -not (Test-Path -LiteralPath $journalFile) -or
    -not (Select-String -LiteralPath $gatewayFile -SimpleMatch "pathname==='/api/task-records'" -Quiet)) {
  throw 'The local Node gateway is missing the V5 task-records API. Reapply the server hotfix before starting.'
}

if (-not $env:SMARTTOKEN_API_KEY) {
  $env:SMARTTOKEN_API_KEY = [guid]::NewGuid().ToString("N")
}
if (-not $env:SMARTSPACE_ACCESS_PASSWORD) {
  $env:SMARTSPACE_ACCESS_PASSWORD = [guid]::NewGuid().ToString("N")
}
$env:SMARTTOKEN_LY_API_KEY = $env:SMARTTOKEN_API_KEY

$env:SMARTTOKEN_LLC_ROOT = Join-Path $root "llc"
$env:SMARTTOKEN_ENCODER_PATH = Join-Path $root "llc\artifacts\encoder"
$env:SMARTTOKEN_QWEN_TOKENIZER = Join-Path $root "llc\artifacts\qwen-tokenizer"
$env:SMARTTOKEN_SYH_WEB_ROOT = Join-Path $root "syh\web"
$env:SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY = "1"
$env:SMARTTOKEN_COURSE_MAX_TOTAL_TOKENS = "32768"
$env:SMARTTOKEN_COURSE_MAX_CALLS = "16"
$env:SMARTTOKEN_SERVICE_FACTORY = "syh.course_factory:create_service"
$env:SMARTTOKEN_RUN_DB = Join-Path $root "syh\logs\course_mock.sqlite3"
$env:SMARTTOKEN_PLAN_ONLY = "0"
# SmartToken plans task/model assignments; no per-task generation is submitted.
$env:SMARTTOKEN_WORKFLOW_MODE = "plan_only"
$env:PORT = "6007"
$env:HOST = "127.0.0.1"
$env:SYH_RUN_SERVICE_URL = "http://127.0.0.1:8202/api/v1/run"
$env:SYH_ROUTES_SERVICE_URL = "http://127.0.0.1:8202/api/v1/routes"
$env:SYH_OFFLINE_SERVICE_BASE_URL = "http://127.0.0.1:8200"
$env:ML_PLAN_SERVICE_URL = "http://127.0.0.1:8101/plans"
$env:ML_SERVICE_API_KEY = $env:SMARTTOKEN_API_KEY

$ly = Start-Process -FilePath $python -ArgumentList @(
  "ly/scripts/serve.py", "--backend", "best_per_dimension",
  "--allow-research-backend", "--acknowledge-research",
  "--splitter", "ml", "--host", "127.0.0.1", "--port", "8101",
  "--api-key", $env:SMARTTOKEN_API_KEY
) -WorkingDirectory $root -WindowStyle Hidden -PassThru

$demo = Start-Process -FilePath $python -ArgumentList @(
  "-m", "uvicorn", "syh.app.api:app", "--host", "127.0.0.1", "--port", "8200"
) -WorkingDirectory $root -WindowStyle Hidden -PassThru

$course = Start-Process -FilePath $python -ArgumentList @(
  "-m", "syh.server", "serve", "--host", "127.0.0.1", "--port", "8202"
) -WorkingDirectory $root -WindowStyle Hidden -PassThru

$web = Start-Process -FilePath $node -ArgumentList @(
  "llc/llm/server/index.js"
) -WorkingDirectory $root -WindowStyle Hidden -PassThru

$basicAuth = "Basic " + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("smartspace:$env:SMARTSPACE_ACCESS_PASSWORD"))
$checks = [ordered]@{
    ly = @{ Uri = "http://127.0.0.1:8101/health"; Headers = @{} }
    demo = @{ Uri = "http://127.0.0.1:8200/openapi.json"; Headers = @{} }
    course = @{ Uri = "http://127.0.0.1:8202/openapi.json"; Headers = @{} }
    web = @{ Uri = "http://127.0.0.1:6007/api/integration/status"; Headers = @{ Authorization = $basicAuth } }
}

foreach ($name in $checks.Keys) {
    if (-not (Wait-HttpOk -Uri $checks[$name].Uri -Headers $checks[$name].Headers)) {
        Stop-Process -Id $ly.Id, $demo.Id, $course.Id, $web.Id -Force -ErrorAction SilentlyContinue
        throw "$name service did not become ready."
    }
}

# Do not accept an older 6007 gateway just because /api/integration/status returns 200.
try {
  $gatewayInfo = Invoke-RestMethod -Uri 'http://127.0.0.1:6007/api/integration/status' `
    -Headers @{ Authorization = $basicAuth } -TimeoutSec 8
  if ($gatewayInfo.task_record_journal_api -ne 'v1' -or $gatewayInfo.gateway_build -ne 'unified-v5.5-plan' -or
      $gatewayInfo.workflow_mode -ne 'plan_only') {
    throw '6007 returned a gateway without the V5.1 task journal capability.'
  }
} catch {
  Stop-Process -Id $ly.Id, $demo.Id, $course.Id, $web.Id -Force -ErrorAction SilentlyContinue
  throw ("SmartToken gateway version check failed: " + $_.Exception.Message)
}

$lyPid = Get-ListeningPid -Port 8101
$demoPid = Get-ListeningPid -Port 8200
$coursePid = Get-ListeningPid -Port 8202
$webPid = Get-ListeningPid -Port 6007
if (-not $lyPid -or -not $demoPid -or -not $coursePid -or -not $webPid) {
    Stop-Process -Id $ly.Id, $demo.Id, $course.Id, $web.Id -Force -ErrorAction SilentlyContinue
    throw "One or more services did not expose a listening PID."
}

$pids = [ordered]@{
    ly = @{ Id = $lyPid; ProcessName = (Get-Process -Id $lyPid).ProcessName; Path = (Get-Process -Id $lyPid).Path }
    demo = @{ Id = $demoPid; ProcessName = (Get-Process -Id $demoPid).ProcessName; Path = (Get-Process -Id $demoPid).Path }
    course = @{ Id = $coursePid; ProcessName = (Get-Process -Id $coursePid).ProcessName; Path = (Get-Process -Id $coursePid).Path }
    web = @{ Id = $webPid; ProcessName = (Get-Process -Id $webPid).ProcessName; Path = (Get-Process -Id $webPid).Path }
}
$pidFile = Join-Path $root "syh\logs\course_mock_pids.json"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $pidFile) | Out-Null
$pids | ConvertTo-Json | Set-Content -LiteralPath $pidFile -Encoding UTF8

Write-Output "LY service: http://127.0.0.1:8101"
Write-Output "SYH Demo API: http://127.0.0.1:8200"
Write-Output "Four-team course Mock API: http://127.0.0.1:8202"
Write-Output "Integrated web: http://127.0.0.1:6007/"
Write-Output "Local access password: $env:SMARTSPACE_ACCESS_PASSWORD"
