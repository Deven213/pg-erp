<#
  PG ERP backend helper for Windows.

  Windows Application Control on this PC blocks the virtual-environment launcher (.venv\Scripts\python.exe),
  so commands run with the uv-managed Python interpreter directly and load packages from .venv.
  All caches stay on E:.

  Usage:  .\scripts\run.ps1 <command>
    setup       install Python 3.12 and dependencies (uv)
    test        run the test suite (in-memory database, never Supabase)
    lint        ruff lint + format check
    contract    compare routes with docs\openapi-v0.1.0.json
    inspect-db  READ-ONLY inspection of the Supabase database from .env
    verify-readonly  READ-ONLY check that models and queries work against Supabase
    check-exposure   READ-ONLY: RLS status and public API role access per table
    serve       run the API at http://127.0.0.1:8000 (Swagger at /docs)
    alembic ... run an Alembic command, e.g. .\scripts\run.ps1 alembic upgrade head --sql
#>
param([Parameter(Position = 0)][string]$Command = "test", [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$env:UV_CACHE_DIR = "E:\pg\.build-cache\uv-cache"
$env:UV_PYTHON_INSTALL_DIR = "E:\pg\.build-cache\uv-python"
$env:TMP = "E:\pg\.build-cache\tmp"; $env:TEMP = $env:TMP
New-Item -ItemType Directory -Force $env:TMP | Out-Null

if ($Command -eq "setup") { uv python install 3.12; uv sync --python 3.12; exit $LASTEXITCODE }

# Find the uv-managed interpreter directly (asking uv would make it probe the blocked .venv launcher).
$py = Get-ChildItem "$env:UV_PYTHON_INSTALL_DIR\cpython-3.12*-windows-x86_64-none\python.exe" -ErrorAction SilentlyContinue |
  Select-Object -First 1 -ExpandProperty FullName
if (-not $py) { Write-Host "Python 3.12 not found. Run: .\scripts\run.ps1 setup"; exit 1 }
$env:PYTHONPATH = "$Root\.venv\Lib\site-packages;$Root"
$env:PYTHONDONTWRITEBYTECODE = "1"

switch ($Command) {
  "test"       { & $py -m pytest -p no:cacheprovider @Rest }
  "lint"       { & $py -m ruff check app tests scripts; & $py -m ruff format --check app tests scripts }
  "contract"   { & $py scripts/compare_contract.py }
  "inspect-db" { & $py scripts/inspect_db.py }
  "verify-readonly" { & $py scripts/verify_readonly.py }
  "check-exposure" { & $py scripts/check_api_exposure.py }
  "export-samples" { & $py scripts/export_contract_samples.py }
  "write-test" { & $py scripts/write_test_rollback.py }
  "serve"      { & $py -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 }
  "alembic"    { & $py -m alembic @Rest }
  default      { Write-Host "Unknown command '$Command'. See the header of scripts/run.ps1."; exit 1 }
}
exit $LASTEXITCODE
