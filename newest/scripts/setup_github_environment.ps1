# SmartToken clean-clone bootstrap (Windows PowerShell 5.1+).
# Creates a *local* .venv, installs checked-in Python dependency specifications,
# and installs both Node workspaces. Does not run tasks or fetch private weights.
[CmdletBinding()]
param(
    [switch]$SkipNode,
    [switch]$SkipPythonPackages,
    [switch]$RunVerification
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$venvPython = Join-Path $root '.venv\Scripts\python.exe'
$venvDir = Join-Path $root '.venv'
$requirements = Join-Path $root 'requirements.txt'

function Assert-ExitCode([string]$Stage) {
    if ($LASTEXITCODE -ne 0) { throw "$Stage failed (exit code $LASTEXITCODE). Keep the first pip/node error for diagnosis." }
}

$required = @(
    'ly\requirements.txt', 'syh\requirements.txt',
    'llc\requirements.txt', 'llc\requirements-recommendation.txt',
    'yjr\requirements-ui.txt',
    'llc\frontend\package.json', 'llc\llm\package.json',
    'scripts\verify_planning_v58.ps1'
)
foreach ($relative in $required) {
    if (-not (Test-Path -LiteralPath (Join-Path $root $relative) -PathType Leaf)) {
        throw "Missing project file: $relative. Restore it from your source repository; do not create an empty placeholder."
    }
}
if (-not (Test-Path -LiteralPath $requirements -PathType Leaf)) {
    throw 'Missing root requirements.txt. Apply the SmartToken GitHub environment bootstrap kit first.'
}

Push-Location $root
try {
    Write-Host "Project root: $root" -ForegroundColor Cyan
    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
        if (Test-Path -LiteralPath $venvDir) {
            throw 'A .venv folder exists, but Scripts/python.exe is missing. Rename that broken local folder before retrying; nothing was deleted.'
        }
        Write-Host 'Creating Python 3.12 virtual environment...' -ForegroundColor Cyan
        if (Get-Command py -ErrorAction SilentlyContinue) {
            & py -3.12 --version
            Assert-ExitCode 'Python 3.12 launcher check'
            & py -3.12 -m venv $venvDir
            Assert-ExitCode 'venv creation'
        }
        elseif (Get-Command python -ErrorAction SilentlyContinue) {
            & python -c 'import sys; assert sys.version_info[:2] == (3, 12)'
            Assert-ExitCode 'Python 3.12 version check'
            & python -m venv $venvDir
            Assert-ExitCode 'venv creation'
        }
        else {
            throw 'Python 3.12 not found. Install Python 3.12 and ensure the py launcher or python command is available.'
        }
    }
    & $venvPython --version
    Assert-ExitCode 'venv interpreter check'
    & $venvPython -c 'import sys; assert sys.version_info[:2] == (3, 12); assert sys.prefix != sys.base_prefix'
    Assert-ExitCode 'venv version check'

    if (-not $SkipPythonPackages) {
        & $venvPython -m pip --version *> $null
        if ($LASTEXITCODE -ne 0) {
            Write-Host 'Installing pip into the venv...' -ForegroundColor Yellow
            & $venvPython -m ensurepip --upgrade
            Assert-ExitCode 'ensurepip'
        }
        Write-Host 'Installing SmartToken Python dependencies from the repo manifests...' -ForegroundColor Cyan
        & $venvPython -m pip install --upgrade pip
        Assert-ExitCode 'pip upgrade'
        & $venvPython -m pip install -r $requirements
        Assert-ExitCode 'Python dependency installation'
        & $venvPython -m pip check
        Assert-ExitCode 'pip dependency consistency check'
    }

    if (-not $SkipNode) {
        if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
            throw 'Node.js is not on PATH. Install Node.js 20+ and retry.'
        }
        if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
            throw 'npm.cmd is not on PATH. Install Node.js 20+ and retry.'
        }
        $version = (& node --version).Trim().TrimStart('v')
        Assert-ExitCode 'Node version check'
        $major = [int](($version -split '\.')[0])
        if ($major -lt 20) { throw "Node.js 20+ required; found $version" }
        foreach ($workspace in @('llc\frontend', 'llc\llm')) {
            $dir = Join-Path $root $workspace
            Push-Location $dir
            try {
                if (Test-Path -LiteralPath 'package-lock.json' -PathType Leaf) {
                    Write-Host "Installing Node dependencies with npm ci: $workspace" -ForegroundColor Cyan
                    & npm.cmd ci
                }
                else {
                    Write-Host "No lockfile, installing with npm install: $workspace" -ForegroundColor Yellow
                    & npm.cmd install
                }
                Assert-ExitCode "npm install ($workspace)"
            }
            finally { Pop-Location }
        }
    }

    Write-Host 'Checking optional/private runtime assets...' -ForegroundColor Cyan
    $env:SMARTTOKEN_PYTHON = $venvPython
    & (Join-Path $root 'scripts\check_environment.ps1')
    Write-Host ''
    Write-Host 'Environment bootstrap finished.' -ForegroundColor Green
    Write-Host 'Next: .\scripts\verify_planning_v58.ps1'
    Write-Host 'After required runtime assets are present: .\scripts\start_course_mock.ps1'
    Write-Host 'Do NOT commit .venv/, node_modules/, local credentials or model weights.'
    if ($RunVerification) {
        Write-Host 'Running source verification...' -ForegroundColor Cyan
        & (Join-Path $root 'scripts\verify_planning_v58.ps1')
        if (-not $?) { throw 'Planning verification failed; inspect the first failing test/output.' }
    }
}
finally { Pop-Location }
