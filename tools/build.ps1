# Build KeyJoy.exe: run the tests first, then PyInstaller, then write the SHA-256.
#   powershell -ExecutionPolicy Bypass -File tools\build.ps1
#   powershell -ExecutionPolicy Bypass -File tools\build.ps1 -Sign -CertThumbprint <thumbprint>   # needs signtool + a code-signing cert
param(
    [switch]$Sign,
    [string]$CertThumbprint = "",
    [string]$OutDir = "dist",
    [string]$WorkDir = "build"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "== tests ==" -ForegroundColor Cyan
python -I -m unittest discover -s tests
if ($LASTEXITCODE -ne 0) { throw "Tests failed - build aborted." }

Write-Host "== PyInstaller (no UPX) ==" -ForegroundColor Cyan
python -m PyInstaller KeyJoy.spec --clean --noconfirm --distpath $OutDir --workpath $WorkDir
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }
$exe = Join-Path $root "$OutDir\KeyJoy.exe"
if (-not (Test-Path $exe)) { throw "Expected output not found: $exe" }

if ($Sign) {
    if (-not $CertThumbprint) { throw "-Sign needs -CertThumbprint" }
    $signtool = (Get-Command signtool.exe -ErrorAction Stop).Source
    & $signtool sign /sha1 $CertThumbprint /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 $exe
    if ($LASTEXITCODE -ne 0) { throw "signtool failed." }
}

$sha = (Get-FileHash $exe -Algorithm SHA256).Hash.ToLower()
$bytes = (Get-Item $exe).Length
$mb = [math]::Round($bytes / 1MB, 1).ToString([Globalization.CultureInfo]::InvariantCulture)
"$sha *KeyJoy.exe" | Set-Content -Encoding ascii "$exe.sha256"
Write-Host ""
Write-Host "Built:  $exe"
Write-Host "Size:   $bytes bytes ($mb MB)"
Write-Host "SHA256: $sha"
$sig = Get-AuthenticodeSignature $exe
Write-Host "Signature: $($sig.Status)"
