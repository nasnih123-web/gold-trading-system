<#
.SYNOPSIS  Checks that the Windows toolchain required by Gold Trading System is installed.
.EXAMPLE   ./scripts/doctor.ps1
#>
. "$PSScriptRoot/_common.ps1"
$errors = 0
function Check($name, [scriptblock]$probe, $minHint, [switch]$Optional) {
  try {
    $v = (& $probe 2>$null | Select-Object -First 1)
    if ($LASTEXITCODE -ne 0 -or -not $v) { throw "missing" }
    Write-Ok "$name : $v"
  } catch {
    if ($Optional) { Write-Warn2 "$name not found (optional). $minHint" } else { Write-Fail "$name not found. $minHint"; $script:errors++ }
  }
}
Write-Step "Gold Trading System - environment doctor"
Write-Host "  OS: $([System.Environment]::OSVersion.VersionString)  PowerShell: $($PSVersionTable.PSVersion)"
Check "Node.js"  { node --version }   "Install Node.js 20+ LTS: https://nodejs.org"
Check "npm"      { npm --version }    "Comes with Node.js"
Check "Python"   { python --version } "Install Python 3.11-3.13: https://python.org (tick 'Add to PATH')"
Check "Rust (rustc)" { rustc --version } "Install via https://rustup.rs (MSVC toolchain)"
Check "Cargo"    { cargo --version }  "Comes with rustup"
Check "Git"      { git --version }    "https://git-scm.com"
Check "Docker"   { docker --version } "Only needed for the dev PostgreSQL container" -Optional
Check "psql"     { psql --version }   "Only needed if you run PostgreSQL natively" -Optional

# WebView2 runtime (required by Tauri on Windows)
$wv = Get-ItemProperty -Path "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" -ErrorAction SilentlyContinue
if (-not $wv) { $wv = Get-ItemProperty -Path "HKCU:\Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" -ErrorAction SilentlyContinue }
if ($wv) { Write-Ok "WebView2 Runtime : $($wv.pv)" } else { Write-Fail "WebView2 Runtime not found. https://developer.microsoft.com/microsoft-edge/webview2/"; $errors++ }

# MSVC build tools (needed by Rust on Windows)
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if ((Test-Path $vswhere) -and (& $vswhere -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath)) { Write-Ok "MSVC C++ Build Tools present" }
else { Write-Fail "MSVC C++ Build Tools missing. Install 'Desktop development with C++' from Visual Studio Build Tools."; $errors++ }

# GPU / WebGPU hint for Liquid Glass
$gpu = Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue | Select-Object -First 1
if ($gpu) { Write-Ok "GPU : $($gpu.Name) (driver $($gpu.DriverVersion)). Liquid Glass needs WebGPU in WebView2; check Settings > System Health." }

Write-Step "Result"
if ($errors -gt 0) { Write-Fail "$errors required item(s) missing."; exit 1 } else { Write-Ok "All required tools found."; exit 0 }
