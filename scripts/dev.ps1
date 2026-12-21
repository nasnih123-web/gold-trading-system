<#
.SYNOPSIS  Runs the app for development.
.DESCRIPTION
  Default: starts the backend (127.0.0.1:8765) and the web panel (http://127.0.0.1:5173).
  -Desktop: runs the Tauri desktop app; the shell starts and supervises the backend itself.
#>
param([switch]$Desktop)
. "$PSScriptRoot/_common.ps1"
if (-not (Test-Path $VenvPy)) { Write-Fail "Backend venv missing. Run ./scripts/setup.ps1 first."; exit 1 }

if ($Desktop) {
  Write-Step "Starting Tauri desktop app (backend supervised by the shell)"
  $env:GTS_BACKEND_DIR = $Backend
  Push-Location $Desktop
  try { npx tauri dev } finally { Pop-Location }
  exit $LASTEXITCODE
}

$token = New-DevToken
$env:GTS_LOCAL_API_TOKEN = $token
$env:GTS_API_HOST = "127.0.0.1"
Write-Step "Starting backend on http://127.0.0.1:8765 (loopback only)"
$be = Start-Process -FilePath $VenvPy -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8765" -WorkingDirectory $Backend -PassThru -NoNewWindow
try {
  $ok = $false
  for ($i = 0; $i -lt 40; $i++) { try { Invoke-RestMethod "http://127.0.0.1:8765/api/v1/health/live" -TimeoutSec 1 | Out-Null; $ok = $true; break } catch { Start-Sleep -Milliseconds 300 } }
  if ($ok) { Write-Ok "Backend is up" } else { Write-Warn2 "Backend did not answer yet; UI will show it as down (fail closed)." }
  Write-Step "Starting web panel on http://127.0.0.1:5173"
  $env:VITE_GTS_TOKEN = $token
  Push-Location $Frontend
  try { npm run dev } finally { Pop-Location }
} finally {
  if ($be -and -not $be.HasExited) { Stop-Process -Id $be.Id -Force; Write-Ok "Backend stopped" }
}
