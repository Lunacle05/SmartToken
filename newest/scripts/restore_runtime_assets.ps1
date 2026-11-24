param(
    [Parameter(Mandatory = $true)]
    [string]$Destination
)

$ErrorActionPreference = "Stop"

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$runtimeRoot = Split-Path -Parent $here
$parts = Get-ChildItem -LiteralPath (Join-Path $runtimeRoot "dist") -Filter "SmartToken_Course_Runtime_Assets.part*" |
    Sort-Object Name

$archive = Join-Path $runtimeRoot "dist\SmartToken_Course_Runtime_Assets.zip"

if ($parts.Count -gt 0) {
  if (Test-Path -LiteralPath $archive) {
    Remove-Item -LiteralPath $archive -Force
  }
  $stream = [System.IO.File]::Open($archive, [System.IO.FileMode]::Create, [System.IO.FileAccess]::Write)
  try {
    foreach ($part in $parts) {
      $bytes = [System.IO.File]::ReadAllBytes($part.FullName)
      $stream.Write($bytes, 0, $bytes.Length)
    }
  } finally {
    $stream.Close()
  }
  Expand-Archive -LiteralPath $archive -DestinationPath $Destination -Force
  exit 0
}

$zVolumes = Get-ChildItem -LiteralPath (Join-Path $runtimeRoot "dist") -Filter "SmartToken_Course_Runtime_Assets.z*" |
    Sort-Object Name

if ($zVolumes.Count -gt 0 -and (Test-Path -LiteralPath $archive)) {
  $unzip = Get-Command unzip -ErrorAction SilentlyContinue
  if ($unzip) {
    & $unzip.Source -o $archive -d $Destination
    exit $LASTEXITCODE
  }

  $zip = Get-Command zip -ErrorAction SilentlyContinue
  if ($zip) {
    $temporary = Join-Path ([IO.Path]::GetTempPath()) ("SmartToken_Course_Runtime_Assets_single_{0}.zip" -f ([guid]::NewGuid().ToString("N")))
    try {
      & $zip.Source -s 0 $archive --out $temporary
      if ($LASTEXITCODE -ne 0) { throw "zip failed to merge split archive" }
      Expand-Archive -LiteralPath $temporary -DestinationPath $Destination -Force
    } finally {
      if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force }
    }
    exit 0
  }
}

throw "No supported runtime assets parts or split ZIP volumes were found."
