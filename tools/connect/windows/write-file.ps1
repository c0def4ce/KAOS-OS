param(
  [Parameter(Mandatory = $true)][string]$Path,
  [Parameter(Mandatory = $true)][string]$Text
)
$ErrorActionPreference = 'Stop'
$directory = Split-Path -Parent $Path
if (-not (Test-Path -LiteralPath $directory)) {
  New-Item -ItemType Directory -Force -Path $directory | Out-Null
}
$utf8 = New-Object System.Text.UTF8Encoding -ArgumentList $false
[System.IO.File]::WriteAllText($Path, $Text, $utf8)
"WROTE $Path"
