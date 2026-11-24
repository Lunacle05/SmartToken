# V5.8 planning-only YJR + SYH verification on Windows (no model API calls).
# Run once from PowerShell: .\scripts\verify_planning_v58.ps1
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Py)) {
    throw "Missing .venv Python at $Py. Activate or create the project venv first."
}
Push-Location $Root
try {
    & $Py -X utf8 -c "import sys; print('Python',sys.version)"
    if ($LASTEXITCODE -ne 0) { throw "Python interpreter check failed" }

    & $Py -X utf8 yjr/scripts/verify_candidate_fixture.py
    if ($LASTEXITCODE -ne 0) { throw "YJR immutable fixture lock check failed" }

    & $Py -X utf8 yjr/scripts/export_evidence_coverage.py --output yjr/data/catalog/research-audit
    if ($LASTEXITCODE -ne 0) { throw "YJR eight-dimensional audit failed" }

    # The startup script can leave plan_only in this PowerShell session.
    # Execution-mode contract tests explicitly need the execute contract.
    # Scope the override ONLY to pytest; planning tests set their own mode.
    $OldMode = $env:SMARTTOKEN_WORKFLOW_MODE
    try {
        $env:SMARTTOKEN_WORKFLOW_MODE = "execute"
        & $Py -X utf8 -m pytest -q yjr/tests syh/tests
    }
    finally {
        if ($null -eq $OldMode) {
            Remove-Item Env:SMARTTOKEN_WORKFLOW_MODE -ErrorAction SilentlyContinue
        }
        else {
            $env:SMARTTOKEN_WORKFLOW_MODE = $OldMode
        }
    }
    if ($LASTEXITCODE -ne 0) { throw "YJR/SYH pytest regression failed" }

    Push-Location (Join-Path $Root "llc\frontend")
    try {
        npm test
        if ($LASTEXITCODE -ne 0) { throw "Frontend npm tests failed" }
        # Added in V5.8.2: explicit per-preference Direct/Split/DAG/Token linkage.
        & node tests/strategy-routing-v582.mjs
        if ($LASTEXITCODE -ne 0) { throw "V5.8.2 strategy-linked UI regression failed" }
        # V5.8.3: independent topology selection, Top 3 budget check and report sync.
        & node tests/structure-first-v583.mjs
        if ($LASTEXITCODE -ne 0) { throw "V5.8.3 topology-first UI regression failed" }
        # V5.8.4: source-aware quality strategies, incomplete evidence clarity.
        & node tests/quality-evidence-v584.mjs
        if ($LASTEXITCODE -ne 0) { throw "V5.8.4 quality-evidence UI regression failed" }
    }
    finally {
        Pop-Location
    }
    Write-Host "V5.8.4 source verification successful. This is NOT Windows running-service E2E."
    Write-Host "Model execution was NOT invoked; inspect your own latest planning UI and task report."
}
finally {
    Pop-Location
}
