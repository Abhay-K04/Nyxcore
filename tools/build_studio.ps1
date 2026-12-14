# Builds the native NYXCORE Studio (WinUI 3) into build\studio\NyxcoreStudio.exe.
# Needs only the .NET 8 SDK (no Visual Studio). NuGet packages are restored on the first build.
#   powershell -ExecutionPolicy Bypass -File tools\build_studio.ps1
param([string]$Configuration = "Release")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$proj = Join-Path $root "native\NyxcoreStudio\NyxcoreStudio.csproj"
$out = Join-Path $root "build\studio"
# Start from an empty folder: publish never removes files a previous build left behind.
if (Test-Path $out) { Remove-Item -Recurse -Force $out }
dotnet publish $proj -c $Configuration -r win-x64 -p:Platform=x64 -o $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Built $out\NyxcoreStudio.exe"
