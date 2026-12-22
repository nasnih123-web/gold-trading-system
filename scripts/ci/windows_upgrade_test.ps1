# Increment 10 — installer upgrade test on the Windows CI runner (spec 12.3 Install / Upgrade / Database Persistence).
#
# 1. Install the published v1.0.0 NSIS setup.exe (GitHub pre-release v1.0.0) silently and launch it, so v1.0.0's own
#    sidecar creates and migrates its SQLite database (schema 0005_v1_trading_core).
#    With -SeedSql, the database is then replaced by the v1.0.0 fixture database (built by the v1.0.0 code through its
#    own API: owner, contract spec, paper account, orders, strategies; FIXTURE/DEMO content, see
#    backend/tests/fixtures/v1_0_0/README.md) and v1.0.0 is started on it once more, so the upgrade carries real rows.
# 2. Stop it and write a marker row into that database (app_settings, owner user) and record the row counts.
# 3. Install this build's setup.exe over it silently, check the installed version, launch it, and wait until its sidecar
#    has migrated the same database to head. Then check: alembic head, marker row kept, no table lost rows.
#
# usage: pwsh scripts/ci/windows_upgrade_test.ps1 -OldSetup <v1.0.0 setup.exe> -NewSetup <rc setup.exe> -Head <revision>
param(
  [Parameter(Mandatory)] [string] $OldSetup,
  [Parameter(Mandatory)] [string] $NewSetup,
  [Parameter(Mandatory)] [string] $Head,
  [Parameter(Mandatory)] [string] $ExpectVersion,
  [string] $SeedSql = ""
)
$ErrorActionPreference = "Stop"
$data = Join-Path $env:APPDATA "dev.goldtradingsystem.desktop"
$db = Join-Path $data "gts.db"

function Get-InstalledEntry {
  Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*" -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -eq "Gold Trading System" } | Select-Object -First 1
}
function Find-AppExe {
  Get-ChildItem "$env:LOCALAPPDATA" -Recurse -Filter gold-trading-system.exe -ErrorAction SilentlyContinue | Select-Object -First 1
}
function Stop-App {
  Get-Process gold-trading-system, gts-backend -ErrorAction SilentlyContinue | Stop-Process -Force
  Start-Sleep 3
}
function Invoke-Py([string] $code) {
  $f = Join-Path $env:RUNNER_TEMP ("check_{0}.py" -f [guid]::NewGuid().ToString("N"))
  Set-Content -Path $f -Value $code -Encoding utf8
  $out = python $f
  if ($LASTEXITCODE -ne 0) { throw "python check failed: $out" }
  return $out
}
function Wait-Revision([string] $want, [int] $seconds) {
  for ($i = 0; $i -lt $seconds; $i++) {
    if (Test-Path $db) {
      $rev = python -c "import sqlite3,sys;c=sqlite3.connect(sys.argv[1]);print(c.execute('select version_num from alembic_version').fetchone()[0])" $db 2>$null
      if ($LASTEXITCODE -eq 0 -and $rev -eq $want) { return $rev }
    }
    Start-Sleep 1
  }
  throw "database did not reach $want within $seconds s (last: $rev)"
}

if (Test-Path $data) { throw "runner already has app data at $data; the upgrade test needs a clean profile" }

"== 1. install v1.0.0: $OldSetup"
Start-Process $OldSetup -ArgumentList "/S" -Wait
$old = Get-InstalledEntry
if (-not $old) { throw "v1.0.0 uninstall entry not found" }
"installed: $($old.DisplayName) $($old.DisplayVersion)"
if ($old.DisplayVersion -ne "1.0.0") { throw "expected DisplayVersion 1.0.0, got $($old.DisplayVersion)" }
$exe = Find-AppExe
if (-not $exe) { throw "v1.0.0 app exe not found" }
$app = Start-Process $exe.FullName -PassThru
Wait-Revision "0005_v1_trading_core" 90 | Out-Null
Start-Sleep 5
Stop-App
"v1.0.0 created $db (schema 0005_v1_trading_core)"

if ($SeedSql) {
  "== 1b. seed: v1.0.0 fixture database from $SeedSql"
  Remove-Item $db, "$db-wal", "$db-shm" -ErrorAction SilentlyContinue
  Invoke-Py @"
import sqlite3
c = sqlite3.connect(r'$db')
c.executescript(open(r'$SeedSql', encoding='utf-8').read())
print('seeded, schema', c.execute('select version_num from alembic_version').fetchone()[0])
"@
  $app = Start-Process $exe.FullName -PassThru
  Start-Sleep 20
  Wait-Revision "0005_v1_trading_core" 30 | Out-Null
  Stop-App
  "v1.0.0 started on the seeded database and left it at 0005_v1_trading_core"
}

"== 2. marker row + row counts"
$counts = Invoke-Py @"
import json, sqlite3, sys
c = sqlite3.connect(r'$db')
if c.execute('select count(*) from users').fetchone()[0] == 0:
    # v1.0.0 creates its owner on the first API call; if the WebView made none yet, add a labelled CI user instead.
    c.execute("insert into users (email, display_name, locale, is_active, id, created_at, updated_at, role) values ('ci-upgrade@local.gts', 'CI upgrade test', 'en', 1, 'c1c1c1c1c1c1c1c1c1c1c1c1c1c1c1c1', datetime('now'), datetime('now'), 'viewer')")
    print('note: no owner row yet; inserted a labelled CI user', file=sys.stderr)
n = c.execute("insert into app_settings (user_id, key, value, updated_at) select id, 'ci_upgrade_marker', '{\"v\": \"written-by-ci-into-v1.0.0-db\"}', datetime('now') from users order by created_at limit 1").rowcount
c.commit()
assert n == 1, 'no user row in the v1.0.0 database to own the marker'
tables = [r[0] for r in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' and name != 'alembic_version'")]
print(json.dumps({t: c.execute(f'select count(*) from "{t}"').fetchone()[0] for t in tables}))
"@
"v1.0.0 row counts: $counts"
Set-Content "$env:RUNNER_TEMP\v100_counts.json" $counts

"== 3. install the release candidate over it: $NewSetup"
Start-Process $NewSetup -ArgumentList "/S" -Wait
$new = Get-InstalledEntry
"installed: $($new.DisplayName) $($new.DisplayVersion)"
if ($new.DisplayVersion -ne $ExpectVersion) { throw "expected DisplayVersion $ExpectVersion, got $($new.DisplayVersion)" }
$entries = @(Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*" -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -eq "Gold Trading System" })
if ($entries.Count -ne 1) { throw "expected one uninstall entry after the upgrade, found $($entries.Count)" }
$exe = Find-AppExe
"exe: $($exe.FullName)  FileVersion=$($exe.VersionInfo.FileVersion)  ProductVersion=$($exe.VersionInfo.ProductVersion)"
$app = Start-Process $exe.FullName -PassThru
Wait-Revision $Head 120 | Out-Null
Start-Sleep 5
Stop-App
Get-Content (Join-Path $data "logs\backend.log") -Tail 15 -ErrorAction SilentlyContinue

"== 4. verify"
Invoke-Py @"
import json, sqlite3
c = sqlite3.connect(r'$db')
rev = c.execute('select version_num from alembic_version').fetchone()[0]
assert rev == '$Head', rev
v = c.execute("select value from app_settings where key = 'ci_upgrade_marker'").fetchone()
assert v and 'written-by-ci-into-v1.0.0-db' in v[0], v
before = json.load(open(r'$env:RUNNER_TEMP\v100_counts.json'))
lost = {t: (n, c.execute(f'select count(*) from "{t}"').fetchone()[0]) for t, n in before.items()}
lost = {t: v for t, v in lost.items() if v[1] < v[0]}
assert not lost, f'rows lost: {lost}'
print(f'UPGRADE OK: schema {rev}, marker kept, {len(before)} v1.0.0 tables kept all rows ({sum(before.values())} rows)')
"@
