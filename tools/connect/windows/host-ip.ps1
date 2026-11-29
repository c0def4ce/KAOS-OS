$ErrorActionPreference = 'Stop'
$address = Get-NetIPAddress -AddressFamily IPv4 |
  Where-Object {
    $_.IPAddress -ne '127.0.0.1' -and
    $_.IPAddress -notlike '169.254.*' -and
    $_.PrefixOrigin -ne 'WellKnown'
  } |
  Sort-Object @{ Expression = { if ($_.InterfaceAlias -like '*vEthernet*') { 1 } else { 0 } } } |
  Select-Object -First 1 -ExpandProperty IPAddress
if (-not $address) {
  throw 'no usable non-loopback IPv4 address found'
}
$address
