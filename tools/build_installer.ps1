# Builds the NYXCORE installer: dist\NYXCORE-Setup-<version>.exe
# Builds dist\ first (tools\build_release.ps1) unless -SkipBuild, then compiles installer\NYXCORE.iss.
# Needs Inno Setup 6 (winget install JRSoftware.InnoSetup) plus everything build_release.ps1 needs.
#   powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1 [-SkipBuild]
param([switch]$SkipBuild)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    if (-not $SkipBuild) {
        & (Join-Path $PSScriptRoot "build_release.ps1")
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    foreach ($f in @("dist\NYXCORE.exe", "dist\studio\NyxcoreStudio.exe")) {
        if (-not (Test-Path $f)) { throw "$f is missing. Run tools\build_release.ps1 first." }
    }

    # One version for the app and its installer: nyxcore\__init__.py
    $m = Select-String -Path "nyxcore\__init__.py" -Pattern '__version__\s*=\s*"([^"]+)"'
    if (-not $m) { throw "No __version__ in nyxcore\__init__.py" }
    $version = $m.Matches[0].Groups[1].Value

    $iscc = (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
    if (-not $iscc) {
        $iscc = @(
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
        ) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    }
    if (-not $iscc) { throw "Inno Setup 6 not found. Install it with: winget install JRSoftware.InnoSetup" }

    & $iscc "/DAppVersion=$version" "installer\NYXCORE.iss"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "Built dist\NYXCORE-Setup-$version.exe"
} finally {
    Pop-Location
}
