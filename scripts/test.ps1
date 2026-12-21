<#
.SYNOPSIS  Runs every automated check and exits non-zero on the first failure category.
#>
param([switch]$SkipRust)
. "$PSScriptRoot/_common.ps1"
$failed = @()
function Run($name, [scriptblock]$b) { Write-Step $name; & $b; if ($LASTEXITCODE -ne 0) { Write-Fail $name; $script:failed += $name } else { Write-Ok $name } }

Push-Location $Backend
try {
  Run "backend: ruff" { & $VenvPy -m ruff check app tests }
  Run "backend: mypy" { & $VenvPy -m mypy app }
  Run "backend: pytest" { & $VenvPy -m pytest -q }
} finally { Pop-Location }

Push-Location $Frontend
try {
  Run "frontend: typecheck" { npm run typecheck }
  Run "frontend: eslint" { npm run lint }
  Run "frontend: vitest" { npm test }
  Run "frontend: production build" { npm run build }
} finally { Pop-Location }

if (-not $SkipRust) {
  Push-Location (Join-Path $Desktop "src-tauri")
  try { Run "desktop: cargo test" { cargo test } } finally { Pop-Location }
}

Write-Step "Summary"
if ($failed.Count) { $failed | ForEach-Object { Write-Fail $_ }; exit 1 } else { Write-Ok "All checks passed"; exit 0 }
