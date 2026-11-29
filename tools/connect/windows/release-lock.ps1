param([Parameter(Mandatory = $true)][string]$Directory)
$ErrorActionPreference = 'Stop'
$lock = Join-Path $Directory '.kaos-lock'
if (Test-Path -LiteralPath $lock) {
  Remove-Item -LiteralPath $lock -Force
  "LOCK_RELEASED $lock"
} else {
  "NO_LOCK $lock"
}
