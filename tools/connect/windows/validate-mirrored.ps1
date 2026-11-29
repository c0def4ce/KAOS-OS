param(
  [string]$Workspace = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path,
  [string]$EvidenceDir = (Join-Path $env:LOCALAPPDATA 'Temp\opencode\mirrored-evidence'),
  [switch]$KeepConfig
)
$ErrorActionPreference = 'Stop'

function ConvertTo-WslPath {
  param([Parameter(Mandatory = $true)][string]$WindowsPath)
  $rooted = [IO.Path]::GetFullPath($WindowsPath)
  $drive = $rooted.Substring(0, 1).ToLowerInvariant()
  $rest = $rooted.Substring(2).Replace('\', '/')
  return "/mnt/$drive$rest"
}

function Write-Log {
  param([Parameter(Mandatory = $true)][string]$Message)
  $Message | Tee-Object -FilePath $logPath -Append
  if ($Message -match '^PASS:|^FAIL:') {
    Write-Host $Message
  }
}

if (-not (Test-Path -LiteralPath $EvidenceDir)) {
  New-Item -ItemType Directory -Path $EvidenceDir -Force | Out-Null
}
$logPath = Join-Path $EvidenceDir 'orchestrator.log'
if (Test-Path -LiteralPath $logPath) {
  Remove-Item -LiteralPath $logPath -Force
}
$wslConfig = Join-Path $env:USERPROFILE '.wslconfig'
$backupPath = Join-Path $EvidenceDir 'wslconfig.original'
$posixConfig = ConvertTo-WslPath $wslConfig
$posixEvidence = ConvertTo-WslPath $EvidenceDir
$posixWorkspace = ConvertTo-WslPath $Workspace
$posixScript = "$posixWorkspace/tools/connect/validate-mirrored.sh"

$hadConfig = Test-Path -LiteralPath $wslConfig
if ($hadConfig) {
  Copy-Item -LiteralPath $wslConfig -Destination $backupPath -Force
  Write-Log "CONFIG_BACKUP source=$wslConfig"
} else {
  Set-Content -LiteralPath $backupPath -Value 'NO_WSLCONFIG' -Encoding ascii
  Write-Log 'CONFIG_BACKUP source=none'
}

function Restore-Config {
  if (-not $KeepConfig) {
    $marker = (Get-Content -LiteralPath $backupPath -Raw).Trim()
    if ($marker -eq 'NO_WSLCONFIG') {
      Remove-Item -LiteralPath $wslConfig -Force -ErrorAction SilentlyContinue
      Write-Log 'CONFIG_RESTORED removed temporary .wslconfig'
    } else {
      Copy-Item -LiteralPath $backupPath -Destination $wslConfig -Force
      Write-Log "CONFIG_RESTORED copied $backupPath"
    }
    & wsl.exe --shutdown | Out-Null
    Write-Log 'WSL_SHUTDOWN restore=default-networking'
    & wsl.exe -d kaos-build --exec true | Out-Null
    Write-Log 'DISTRO_WARMED kaos-build'
  } else {
    Write-Log 'CONFIG_KEPT reason=-KeepConfig; temporary mirrored config remains active'
  }
}

try {
  Set-Content -LiteralPath $wslConfig -Value @(
    '[wsl2]',
    'networkingMode=mirrored',
    'firewall=true'
  ) -Encoding ascii
  Write-Log 'CONFIG_WRITTEN networkingMode=mirrored firewall=true'

  & wsl.exe --shutdown | Out-Null
  if ($LASTEXITCODE -ne 0) { throw "wsl --shutdown failed with $LASTEXITCODE" }
  Write-Log 'WSL_SHUTDOWN mirrored=applying'

  & wsl.exe -d kaos-build --exec true | Out-Null
  if ($LASTEXITCODE -ne 0) { throw "starting kaos-build failed with $LASTEXITCODE" }
  Write-Log 'DISTRO_WARMED kaos-build'

  & wsl.exe -d kaos-build --exec env "EVIDENCE_DIR=$posixEvidence" "WSL_CONFIG=$posixConfig" bash $posixScript
  if ($LASTEXITCODE -ne 0) { throw "mirrored validation failed with $LASTEXITCODE" }
  Write-Log 'PASS: mirrored networking orchestration completed'
} catch {
  Write-Log "FAIL: $($_.Exception.Message)"
  throw
} finally {
  Restore-Config
}
