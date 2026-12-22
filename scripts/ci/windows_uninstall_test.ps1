# Increment 10 — silent uninstall test on the Windows CI runner (spec 12.3 Uninstall).
# Runs the NSIS uninstaller from the registry entry with /S and checks that the program files, the uninstall entry and
# the running processes are gone. User data in %APPDATA% is reported (NSIS keeps it unless the user ticks
# "delete app data" in the interactive uninstaller), so a reinstall finds the same database.
$ErrorActionPreference = "Stop"
Get-Process gold-trading-system, gts-backend -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 3
$entry = Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*" -ErrorAction SilentlyContinue |
  Where-Object { $_.DisplayName -eq "Gold Trading System" } | Select-Object -First 1
if (-not $entry) { throw "no uninstall entry" }
"uninstalling $($entry.DisplayName) $($entry.DisplayVersion): $($entry.UninstallString)"
$exe = ($entry.UninstallString -replace '^"([^"]+)".*$', '$1')
$dir = Split-Path $exe
Start-Process $exe -ArgumentList "/S" -Wait
for ($i = 0; $i -lt 30 -and (Test-Path (Join-Path $dir "gold-trading-system.exe")); $i++) { Start-Sleep 1 }  # NSIS re-spawns itself from %TEMP%
if (Test-Path (Join-Path $dir "gold-trading-system.exe")) { throw "program files still present in $dir" }
$left = Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*" -ErrorAction SilentlyContinue |
  Where-Object { $_.DisplayName -eq "Gold Trading System" }
if ($left) { throw "uninstall entry still present" }
$procs = @(Get-Process gold-trading-system, gts-backend -ErrorAction SilentlyContinue)
if ($procs.Count) { throw "processes still running after uninstall" }
$data = Join-Path $env:APPDATA "dev.goldtradingsystem.desktop"
"user data after silent uninstall: " + $(if (Test-Path (Join-Path $data "gts.db")) { "kept ($data\gts.db)" } else { "removed" })
"UNINSTALL OK: program files, uninstall entry and processes removed"
