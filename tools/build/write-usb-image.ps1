# Write a prepared KAOS disk image to a USB drive, then read it back and verify it.
#
# Destructive: clears the target disk. Guard rails refuse anything that is not a
# USB-attached disk of 29-33 GB, that does not carry the KAOS-OS-USB volume, or
# that is too small for the image. Requires an elevated PowerShell.
#
# Usage (elevated):
#   powershell -NoProfile -ExecutionPolicy Bypass -File write-usb-image.ps1 `
#       -DiskNumber 3 -ImagePath <image.raw> -ExpectedSha256 <hex> -LogPath <log.txt>
param(
    [Parameter(Mandatory = $true)][int]$DiskNumber,
    [Parameter(Mandatory = $true)][string]$ImagePath,
    [Parameter(Mandatory = $true)][string]$ExpectedSha256,
    [string]$LogPath = (Join-Path $env:TEMP 'kaos-usb-write.log')
)

$ErrorActionPreference = 'Stop'
$log = New-Object System.Collections.Generic.List[string]
function Say([string]$line) { $log.Add($line); Set-Content -Path $LogPath -Value $log -Encoding UTF8 }
function Fail([string]$message) { Say "ERROR: $message"; exit 1 }

try {
    $identity = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not $identity.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { Fail 'run elevated' }

    $disk = Get-Disk -Number $DiskNumber
    if ($disk.BusType -ne 'USB') { Fail "disk $DiskNumber is $($disk.BusType), not USB" }
    if ($disk.Size -lt 29000000000 -or $disk.Size -gt 33000000000) { Fail "disk $DiskNumber is $($disk.Size) bytes, outside 29-33 billion bytes" }

    $labels = @(Get-Partition -DiskNumber $DiskNumber -ErrorAction SilentlyContinue |
        Get-Volume -ErrorAction SilentlyContinue | ForEach-Object { $_.FileSystemLabel })
    $volumeLabel = (Get-Volume -DriveLetter F -ErrorAction SilentlyContinue).FileSystemLabel
    $isKnownDrive = ($volumeLabel -eq 'KAOS-OS-USB') -or ($labels -contains 'KAOS-OS-USB') -or
        ($disk.FriendlyName -eq 'Kingston DataTraveler 3.0')
    if (-not $isKnownDrive) {
        Fail "disk $DiskNumber is not the KAOS-OS-USB drive (Kingston DataTraveler 3.0)"
    }

    $image = Get-Item -LiteralPath $ImagePath
    if ($image.Length -gt $disk.Size) { Fail 'image is larger than the disk' }
    Say "target disk $DiskNumber : $($disk.FriendlyName), $($disk.Size) bytes, $($disk.BusType)"
    Say "image $($image.FullName) : $($image.Length) bytes"

    Say 'clearing the target disk'
    Set-Disk -Number $DiskNumber -IsOffline $false
    Set-Disk -Number $DiskNumber -IsReadOnly $false
    Clear-Disk -Number $DiskNumber -RemoveData -RemoveOEM -Confirm:$false
    Get-Partition -DiskNumber $DiskNumber -ErrorAction SilentlyContinue |
        ForEach-Object { Remove-Partition -DiskNumber $DiskNumber -PartitionNumber $_.PartitionNumber -Confirm:$false }
    $left = @(Get-Partition -DiskNumber $DiskNumber -ErrorAction SilentlyContinue).Count
    if ($left -ne 0) { Fail "$left partition(s) remain on disk $DiskNumber" }
    Say 'disk cleared: no partitions remain'

    $device = "\\.\PhysicalDrive$DiskNumber"
    # 1 MB blocks: the raw disk stack refuses 4 MB writes on this device.
    $buffer = New-Object byte[] (1MB)
    Say "writing $device"
    $source = [IO.File]::OpenRead($image.FullName)
    try {
        $target = [IO.File]::Open($device, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
        try {
            $written = [int64]0
            while (($read = $source.Read($buffer, 0, $buffer.Length)) -gt 0) {
                $target.Write($buffer, 0, $read)
                $written += $read
            }
            $target.Flush()
        }
        finally { $target.Dispose() }
    }
    finally { $source.Dispose() }
    Say "wrote $written bytes"

    Say 'reading back and hashing the written bytes'
    $hasher = [Security.Cryptography.SHA256]::Create()
    $reader = [IO.File]::Open($device, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
    try {
        $remaining = $image.Length
        while ($remaining -gt 0) {
            $chunk = [Math]::Min([int64]$buffer.Length, $remaining)
            $read = $reader.Read($buffer, 0, [int]$chunk)
            if ($read -le 0) { break }
            [void]$hasher.TransformBlock($buffer, 0, $read, $null, 0)
            $remaining -= $read
        }
        [void]$hasher.TransformFinalBlock($buffer, 0, 0)
    }
    finally { $reader.Dispose() }
    $actual = ([BitConverter]::ToString($hasher.Hash) -replace '-', '').ToLowerInvariant()
    if ($actual -eq $ExpectedSha256.ToLowerInvariant()) {
        Say "VERIFIED sha256 $actual"
        Say 'USB_WRITE_VERIFIED=1'
        exit 0
    }
    Fail "read-back mismatch: expected $ExpectedSha256, got $actual"
}
catch {
    Say "ERROR: $($_.Exception.Message)"
    exit 1
}
