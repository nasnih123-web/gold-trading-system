# Shared helpers for GTS PowerShell scripts.
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$Script:Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$Script:Backend = Join-Path $Root "backend"
$Script:Frontend = Join-Path $Root "frontend"
$Script:Desktop = Join-Path $Root "desktop"
$Script:VenvPy = Join-Path $Backend ".venv\Scripts\python.exe"

function Write-Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg) { Write-Host "  [OK]   $msg" -ForegroundColor Green }
function Write-Warn2($msg) { Write-Host "  [WARN] $msg" -ForegroundColor Yellow }
function Write-Fail($msg) { Write-Host "  [FAIL] $msg" -ForegroundColor Red }

function Test-Cmd($name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }

function Invoke-Checked([string]$what, [scriptblock]$block) {
  & $block
  if ($LASTEXITCODE -ne 0) { Write-Fail "$what failed (exit $LASTEXITCODE)"; exit $LASTEXITCODE }
  Write-Ok $what
}

function New-DevToken { -join ((1..32) | ForEach-Object { '{0:x2}' -f (Get-Random -Maximum 256) }) }
