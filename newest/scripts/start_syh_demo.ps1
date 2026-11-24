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

if (-not $env:SMARTSPACE_ACCESS_PASSWORD) {
  $env:SMARTSPACE_ACCESS_PASSWORD = [guid]::NewGuid().ToString("N")
}

$env:SMARTTOKEN_LLC_ROOT = Join-Path $root "llc"
$env:SMARTTOKEN_ENCODER_PATH = Join-Path $root "llc\artifacts\encoder"
$env:SMARTTOKEN_QWEN_TOKENIZER = Join-Path $root "llc\artifacts\qwen-tokenizer"
$env:SMARTTOKEN_SYH_WEB_ROOT = Join-Path $root "syh\web"
$env:SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY = "1"
$env:SMARTTOKEN_PLAN_ONLY = "0"
$env:SYH_OFFLINE_SERVICE_BASE_URL = "http://127.0.0.1:8200"
$env:PORT = "6007"
$env:HOST = "127.0.0.1"

$demo = Start-Process -FilePath $python -ArgumentList @("-m", "uvicorn", "syh.app.api:app", "--host", "127.0.0.1", "--port", "8200") -WorkingDirectory $root -WindowStyle Hidden -PassThru
$web = Start-Process -FilePath $node -ArgumentList @("llc/llm/server/index.js") -WorkingDirectory $root -WindowStyle Hidden -PassThru

$basicAuth = "Basic " + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("smartspace:$env:SMARTSPACE_ACCESS_PASSWORD"))
if (-not (Wait-HttpOk -Uri "http://127.0.0.1:8200/openapi.json")) {
    Stop-Process -Id $demo.Id, $web.Id -Force -ErrorAction SilentlyContinue
    throw "SYH Demo API did not become ready."
}
if (-not (Wait-HttpOk -Uri "http://127.0.0.1:6007/api/integration/status" -Headers @{ Authorization = $basicAuth })) {
    Stop-Process -Id $demo.Id, $web.Id -Force -ErrorAction SilentlyContinue
    throw "Integrated web did not become ready."
}

$demoPid = Get-ListeningPid -Port 8200
$webPid = Get-ListeningPid -Port 6007
if (-not $demoPid -or -not $webPid) {
    Stop-Process -Id $demo.Id, $web.Id -Force -ErrorAction SilentlyContinue
    throw "One or more services did not expose a listening PID."
}

$pids = [ordered]@{
    demo = @{ Id = $demoPid; ProcessName = (Get-Process -Id $demoPid).ProcessName; Path = (Get-Process -Id $demoPid).Path }
    web = @{ Id = $webPid; ProcessName = (Get-Process -Id $webPid).ProcessName; Path = (Get-Process -Id $webPid).Path }
}
$pidFile = Join-Path $root "syh\logs\demo_pids.json"
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $pidFile) | Out-Null
$pids | ConvertTo-Json | Set-Content -LiteralPath $pidFile -Encoding UTF8

Write-Output "SYH Demo API: http://127.0.0.1:8200"
Write-Output "Integrated web: http://127.0.0.1:6007/"
Write-Output "Local access password: $env:SMARTSPACE_ACCESS_PASSWORD"
