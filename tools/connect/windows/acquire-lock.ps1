param([Parameter(Mandatory = $true)][string]$Directory)
$ErrorActionPreference = 'Stop'
$lock = Join-Path $Directory '.kaos-lock'
if (Test-Path -LiteralPath $lock) {
  throw "lock already held: $lock"
}
$stream = [System.IO.File]::Open(
  $lock,
  [System.IO.FileMode]::CreateNew,
  [System.IO.FileAccess]::Write,
  [System.IO.FileShare]::None
)
try {
  $bytes = [System.Text.Encoding]::UTF8.GetBytes('windows')
  $stream.Write($bytes, 0, $bytes.Length)
} finally {
  $stream.Dispose()
}
"LOCK_ACQUIRED $lock"
