# Builds a runnable NYXCORE into dist\:
#   dist\NYXCORE.exe            engine, tray and local API (PyInstaller, from NYXCORE.spec)
#   dist\studio\NyxcoreStudio.exe  the native Studio (WinUI 3)
# Needs Python with requirements.txt installed and the .NET 8 SDK.
#   powershell -ExecutionPolicy Bypass -File tools\build_release.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    & (Join-Path $PSScriptRoot "build_studio.ps1")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $py = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "python" }
    & $py -m PyInstaller --noconfirm NYXCORE.spec
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $studio = Join-Path $root "dist\studio"
    if (Test-Path $studio) { Remove-Item -Recurse -Force $studio }
    Copy-Item -Recurse (Join-Path $root "build\studio") $studio
    Write-Host "Built dist\NYXCORE.exe and dist\studio\NyxcoreStudio.exe"
} finally {
    Pop-Location
}
