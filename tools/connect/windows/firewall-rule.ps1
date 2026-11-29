param(
  [Parameter(Mandatory = $true)][ValidateSet('add', 'remove')][string]$Action,
  [Parameter(Mandatory = $true)][int]$Port,
  [string]$Name = 'KAOS PoC mirrored probe'
)
$ErrorActionPreference = 'Stop'
$principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
$isAdmin = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
  "FIREWALL_RULE_SKIPPED action=$Action reason=not-elevated"
  exit 2
}
if ($Action -eq 'add') {
  New-NetFirewallRule -DisplayName $Name -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow -ErrorAction Stop | Out-Null
  "FIREWALL_RULE_ADDED name=$Name port=$Port"
} else {
  Remove-NetFirewallRule -DisplayName $Name -ErrorAction SilentlyContinue | Out-Null
  "FIREWALL_RULE_REMOVED name=$Name port=$Port"
}
