# Roll back to a snapshot. Usage:
#   powershell -File tools\restore.ps1            # lists snapshots
#   powershell -File tools\restore.ps1 <folder>   # restores that snapshot
param([string]$Snapshot = "")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "managed-files.ps1")
$all = Join-Path $root "_backups"
if (-not $Snapshot) {
    Write-Host "Available snapshots:"
    Get-ChildItem $all -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike "_*" } | Sort-Object Name | ForEach-Object { Write-Host "  $($_.Name)" }
    exit 0
}
$src = Join-Path $all $Snapshot
if (-not (Test-Path $src)) { throw "Snapshot not found: $src" }
& (Join-Path $PSScriptRoot "backup.ps1") -Name "pre-restore"
$inSnap = @(Get-Content (Join-Path $src "MANIFEST.txt"))
$aside = Join-Path $all ("_moved-aside-" + (Get-Date -Format "yyyyMMdd-HHmmss-fff"))
foreach ($rel in $ManagedFiles) {
    $live = Join-Path $root $rel
    if ($inSnap -contains $rel) {
        New-Item -ItemType Directory -Force (Split-Path -Parent $live) | Out-Null
        Copy-Item -LiteralPath (Join-Path $src $rel) -Destination $live -Force
        Write-Host "restored  $rel"
    } elseif (Test-Path -LiteralPath $live) {
        $t = Join-Path $aside $rel
        New-Item -ItemType Directory -Force (Split-Path -Parent $t) | Out-Null
        Move-Item -LiteralPath $live -Destination $t -Force
        Write-Host "moved aside (not in snapshot)  $rel"
    }
}
Write-Host "Done. Snapshot '$Snapshot' restored."
