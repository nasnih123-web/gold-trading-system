<#
.SYNOPSIS  Installs all project dependencies (backend venv, frontend, desktop CLI) and prepares .env.
.PARAMETER WithDatabase  Also start the dev PostgreSQL container and run migrations (needs Docker).
#>
param([switch]$WithDatabase)
. "$PSScriptRoot/_common.ps1"

Write-Step "Checking toolchain"
& "$PSScriptRoot/doctor.ps1"
if ($LASTEXITCODE -ne 0) { Write-Warn2 "Doctor reported missing tools. Continuing with what is available." }

Write-Step "Backend (Python venv)"
Push-Location $Backend
try {
  if (-not (Test-Path $VenvPy)) { Invoke-Checked "create venv" { python -m venv .venv } }
  Invoke-Checked "pip install" { & $VenvPy -m pip install --upgrade pip -q; & $VenvPy -m pip install -r requirements-dev.txt -q }
} finally { Pop-Location }

Write-Step "Frontend (npm ci)"
Push-Location $Frontend
try { Invoke-Checked "npm ci (frontend)" { npm ci --no-audit --no-fund } } finally { Pop-Location }

Write-Step "Desktop (Tauri CLI)"
Push-Location $Desktop
try { Invoke-Checked "npm ci (desktop)" { npm ci --no-audit --no-fund } } finally { Pop-Location }

Write-Step ".env"
$envFile = Join-Path $Root ".env"
if (-not (Test-Path $envFile)) {
  (Get-Content (Join-Path $Root ".env.example")) -replace "change-me-dev-only", (New-DevToken) | Set-Content $envFile
  Copy-Item $envFile (Join-Path $Backend ".env")
  Write-Ok "Created .env with a random dev token (not committed)."
} else { Write-Ok ".env already exists - left unchanged." }

if ($WithDatabase) {
  Write-Step "PostgreSQL (Docker Compose)"
  if (-not (Test-Cmd docker)) { Write-Fail "Docker not installed."; exit 1 }
  Invoke-Checked "docker compose up" { docker compose -f (Join-Path $Root "docker-compose.yml") up -d --wait }
  Push-Location $Backend
  try { Invoke-Checked "alembic upgrade head" { & $VenvPy -m alembic upgrade head } } finally { Pop-Location }
}
Write-Step "Done. Next: ./scripts/dev.ps1  (or ./scripts/dev.ps1 -Desktop)"
