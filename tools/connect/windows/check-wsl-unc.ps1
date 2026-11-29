param([Parameter(Mandatory = $true)][string]$UncPath)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $UncPath)) {
  throw ("WSL UNC path is not visible: {0}" -f $UncPath)
}
"WSL_UNC_OK $UncPath"
