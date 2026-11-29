param(
  [Parameter(Mandatory = $true)][string]$PidFile
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $PidFile)) {
  'HOST_SERVER_STOPPED reason=no-pid-file'
  exit 0
}
$lines = @(Get-Content -LiteralPath $PidFile)
$targetPid = 0
if ($lines.Count -gt 0 -and [int]::TryParse($lines[0], [ref]$targetPid)) {
  try {
    $process = Get-Process -Id $targetPid -ErrorAction Stop
    Stop-Process -Id $process.Id -Force -ErrorAction Stop
    "HOST_SERVER_STOPPED pid=$targetPid"
  } catch {
    "HOST_SERVER_STOPPED pid=$targetPid reason=already-exited"
  }
} else {
  'HOST_SERVER_STOPPED reason=invalid-pid-file'
}
Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
