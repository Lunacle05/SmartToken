$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root "syh\logs"
$stopped = @()

Get-ChildItem -LiteralPath $logDir -Filter "*_pids.json" -ErrorAction SilentlyContinue | ForEach-Object {
  $pids = Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json
  foreach ($property in $pids.PSObject.Properties) {
    $record = $property.Value
    $id = [int]$record.Id
    $process = Get-Process -Id $id -ErrorAction SilentlyContinue
    if ($process -and $process.ProcessName -eq $record.ProcessName -and $process.Path -eq $record.Path) {
      Stop-Process -Id $id -Force
      $stopped += $id
    } elseif ($process) {
      Write-Warning "Process $id did not match the recorded startup identity; not stopped."
    }
  }
  Remove-Item -LiteralPath $_.FullName -Force
}

Write-Output ("Stopped processes: " + ($stopped -join ", "))
