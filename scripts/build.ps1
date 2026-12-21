<#
.SYNOPSIS  Builds the Windows installer (NSIS + MSI). Unsigned in Phase 0.
.NOTES     End users still need Python 3.11+ for the bundled backend in Phase 0 (see docs/architecture/DEPLOYMENT_ARCHITECTURE.md).
#>
. "$PSScriptRoot/_common.ps1"
Write-Step "Building frontend"
Push-Location $Frontend
try { Invoke-Checked "frontend build" { npm run build } } finally { Pop-Location }
Write-Step "Building Tauri installer"
Push-Location $Desktop
try { Invoke-Checked "tauri build" { npx tauri build } } finally { Pop-Location }
$out = Join-Path $Desktop "src-tauri\target\release\bundle"
Write-Ok "Installers: $out"
Get-ChildItem -Recurse $out -Include *.exe,*.msi | ForEach-Object { "  {0}  {1:N1} MB  SHA256 {2}" -f $_.Name, ($_.Length/1MB), (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
