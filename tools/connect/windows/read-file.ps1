param(
  [Parameter(Mandatory = $true)][string]$Path,
  [Parameter(Mandatory = $true)][string]$Expected
)
$ErrorActionPreference = 'Stop'
$utf8 = New-Object System.Text.UTF8Encoding -ArgumentList $false
$actual = [System.IO.File]::ReadAllText($Path, $utf8)
if ($actual -cne $Expected) {
  throw ("content mismatch in {0}: expected '{1}', got '{2}'" -f $Path, $Expected, $actual)
}
"READ_OK $Path"
