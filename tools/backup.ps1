# Snapshot of every file KeyJoy tooling manages. Usage:
#   powershell -File tools\backup.ps1 [-Name before-fixes]
# Snapshots go to <project>\_backups\<timestamp>[-name]\ . app.py is never touched.
param([string]$Name = "")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "managed-files.ps1")
$stamp = Get-Date -Format "yyyyMMdd-HHmmss-fff"
if ($Name) { $stamp = "$stamp-$Name" }
$dest = Join-Path $root "_backups\$stamp"
New-Item -ItemType Directory -Force $dest | Out-Null
$saved = @()
foreach ($rel in $ManagedFiles) {
    $src = Join-Path $root $rel
    if (Test-Path -LiteralPath $src) {
        $target = Join-Path $dest $rel
        New-Item -ItemType Directory -Force (Split-Path -Parent $target) | Out-Null
        Copy-Item -LiteralPath $src -Destination $target -Force
        $saved += $rel
    }
}
$saved | Set-Content -Encoding utf8 (Join-Path $dest "MANIFEST.txt")
Write-Host "Backup created: $dest ($($saved.Count) files)"
