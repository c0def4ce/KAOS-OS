param(
  [Parameter(Mandatory = $true)][string]$WindowsPath,
  [Parameter(Mandatory = $true)][string]$ExpectedPosixPath
)
$ErrorActionPreference = 'Stop'

# Clients must call /v0/capabilities before any other operation.
$capabilities = Invoke-RestMethod -Uri 'http://127.0.0.1:7610/v0/capabilities' -TimeoutSec 10
if ($capabilities.adapter.kind -ne 'wsl') {
  throw ("unexpected adapter: {0}" -f $capabilities.adapter.kind)
}

$payload = @{ path = $WindowsPath; direction = 'win32->posix' } | ConvertTo-Json -Compress
$translated = Invoke-RestMethod `
  -Uri 'http://127.0.0.1:7610/v0/paths/translate' `
  -Method Post -ContentType 'application/json' -Body $payload -TimeoutSec 10
if ($translated.path -ne $ExpectedPosixPath) {
  throw ("unexpected translation: {0}" -f $translated.path)
}

$mode = 'default-nat'
$wslconfig = Join-Path $env:USERPROFILE '.wslconfig'
if (Test-Path -LiteralPath $wslconfig) {
  $match = Select-String -Path $wslconfig -Pattern '^\s*networkingMode\s*=\s*(\S+)'
  if ($match) {
    $mode = $match.Matches[0].Groups[1].Value
  }
}

"HOST_API_OK adapter={0} mode={1} translated={2}" -f `
  $capabilities.adapter.kind, $mode, $translated.path
