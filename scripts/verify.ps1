$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$python = (Resolve-Path 'backend/.venv/Scripts/python.exe').Path
Push-Location backend
try {
  & $python -m ruff check .
  if ($LASTEXITCODE) { exit $LASTEXITCODE }
  & $python -m pytest --cov=app --cov=mock_shc
  if ($LASTEXITCODE) { exit $LASTEXITCODE }
  & $python -m app.cli --dry-run --output ../data/output/dry-run
  if ($LASTEXITCODE) { exit $LASTEXITCODE }
} finally { Pop-Location }
$env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8000'
foreach ($check in @('lint', 'typecheck', 'test', 'build')) {
  npm.cmd --prefix frontend run $check
  if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
New-Item -ItemType File -Force 'frontend/.next/migrateflow-local-build' | Out-Null
