param(
  [Parameter(Mandatory = $true)][int]$Port,
  [Parameter(Mandatory = $true)][string]$Directory,
  [Parameter(Mandatory = $true)][string]$PidFile,
  [string]$Marker = 'kaos-mirror-probe'
)
$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $Directory)) {
  New-Item -ItemType Directory -Path $Directory -Force | Out-Null
}
$markerPath = Join-Path $Directory "$Marker.txt"
Set-Content -LiteralPath $markerPath -Value 'KAOS_MIRROR_HOST_OK' -Encoding ascii

$python = ((& py.exe -3 -c 'import sys; print(sys.executable)') | Select-Object -Last 1).Trim()
if (-not $python -or -not (Test-Path -LiteralPath $python)) {
  throw "could not resolve the Python 3 executable from py.exe: '$python'"
}
$quotedDirectory = '"' + $Directory + '"'
$arguments = @('-m', 'http.server', [string]$Port, '--bind', '0.0.0.0', '--directory', $quotedDirectory)
$process = Start-Process -FilePath $python -ArgumentList $arguments -WindowStyle Hidden -PassThru
Set-Content -LiteralPath $PidFile -Value $process.Id -Encoding ascii
Start-Sleep -Milliseconds 750
if ($process.HasExited) {
  throw "host HTTP server exited early with code $($process.ExitCode)"
}
"HOST_SERVER_STARTED pid=$($process.Id) port=$Port marker=$Marker"
