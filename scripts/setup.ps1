param([string]$Python = 'python')

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
if (!(Get-Command node.exe -ErrorAction SilentlyContinue) -or
    !(Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
  throw 'Install Node.js 24 with npm before running setup.'
}
node.exe -e "const [major,minor] = process.versions.node.split('.').map(Number); process.exit(major < 20 || (major === 20 && minor < 9) ? 1 : 0)"
if ($LASTEXITCODE) { throw 'Next.js requires Node.js 20.9 or later. Use Node.js 24 for this project.' }

$venvPython = 'backend/.venv/Scripts/python.exe'
if (!(Test-Path $venvPython)) {
  if (!(Get-Command $Python -ErrorAction SilentlyContinue)) {
    throw 'Install Python 3.12 or supply its executable with -Python.'
  }
  & $Python -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'
  if ($LASTEXITCODE) { throw 'MigrateFlow requires Python 3.12. Supply its executable with -Python.' }
  & $Python -m venv backend/.venv
  if ($LASTEXITCODE) { throw 'Could not create backend/.venv.' }
}
& $venvPython -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'
if ($LASTEXITCODE) { throw 'backend/.venv must use Python 3.12.' }

$backendStamp = 'backend/.venv/migrateflow-dependencies.sha256'
$backendHash = (Get-FileHash backend/requirements.txt,backend/requirements-dev.txt,backend/constraints.txt).Hash -join ':'
if (!(Test-Path $backendStamp) -or (Get-Content $backendStamp -Raw) -ne $backendHash) {
  & $venvPython -m pip install -r backend/requirements-dev.txt -c backend/constraints.txt
  if ($LASTEXITCODE) { throw 'Backend dependency installation failed.' }
  Set-Content $backendStamp $backendHash -NoNewline
}

$frontendStamp = 'frontend/node_modules/.migrateflow-lock.sha256'
$frontendHash = (Get-FileHash frontend/package.json,frontend/package-lock.json).Hash -join ':'
if (!(Test-Path 'frontend/node_modules/next/package.json') -or !(Test-Path $frontendStamp) -or
    (Get-Content $frontendStamp -Raw) -ne $frontendHash) {
  npm.cmd --prefix frontend ci
  if ($LASTEXITCODE) { throw 'Frontend dependency installation failed.' }
  Set-Content $frontendStamp $frontendHash -NoNewline
}
Write-Output 'Ready: backend/.venv and frontend/node_modules'
