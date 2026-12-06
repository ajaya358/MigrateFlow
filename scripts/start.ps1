$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$frontend = Join-Path $root 'frontend'
$python = Join-Path $root 'backend/.venv/Scripts/python.exe'
$node = (Get-Command node.exe).Source
$standalone = Join-Path $frontend '.next/standalone'
$logs = Join-Path $root '.runtime/logs'

foreach ($port in @(8000, 3000)) {
  $existing = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
  if ($existing) {
    throw "Port $port is already in use by PID $($existing.OwningProcess -join ', ')."
  }
}
if (!(Test-Path $python) -or !(Test-Path (Join-Path $frontend 'node_modules/next/package.json'))) {
  throw 'Run scripts/setup.ps1 before starting the console.'
}
$localBuild = Join-Path $frontend '.next/migrateflow-local-build'
if (!(Test-Path (Join-Path $standalone 'server.js')) -or !(Test-Path $localBuild)) {
  $previousBase = $env:NEXT_PUBLIC_API_BASE_URL
  try {
    $env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8000'
    npm.cmd --prefix $frontend run build
    if ($LASTEXITCODE) { throw 'The frontend production build failed.' }
    New-Item -ItemType File -Force -Path $localBuild | Out-Null
  } finally {
    $env:NEXT_PUBLIC_API_BASE_URL = $previousBase
  }
}

New-Item -ItemType Directory -Path $logs -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $frontend '.next/static') -Destination (Join-Path $standalone '.next') -Recurse -Force

$processes = @()
$saved = @{}
try {
  foreach ($name in @('APP_ENV', 'DEMO_MODE', 'ALLOW_CUSTOM_UPLOADS', 'SHC_API_EXTERNAL_MOCK', 'ALLOWED_ORIGINS', 'PORT', 'HOSTNAME')) {
    $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
  }
  $env:APP_ENV = 'local'
  $env:DEMO_MODE = 'true'
  $env:ALLOW_CUSTOM_UPLOADS = 'true'
  $env:SHC_API_EXTERNAL_MOCK = '0'
  $env:ALLOWED_ORIGINS = 'http://localhost:3000'
  $processes += Start-Process -FilePath $python -WorkingDirectory (Join-Path $root 'backend') `
    -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000','--no-access-log' `
    -WindowStyle Hidden -PassThru -RedirectStandardError (Join-Path $logs 'backend-local.log')
  $env:HOSTNAME = '127.0.0.1'
  $env:PORT = '3000'
  $processes += Start-Process -FilePath $node -WorkingDirectory $standalone -ArgumentList 'server.js' `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'frontend-local.log') `
    -RedirectStandardError (Join-Path $logs 'frontend-local-error.log')

  foreach ($path in @('8000/health', '8000/docs', '3000/')) {
    $ready = $false
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
      try {
        $response = Invoke-WebRequest "http://127.0.0.1:$path" -TimeoutSec 2
        $ready = $response.StatusCode -eq 200
        if ($ready) { break }
      } catch {
        Start-Sleep -Milliseconds 350
      }
    }
    if (!$ready) { throw "MigrateFlow did not respond on $path. Check the logs in $logs." }
    Write-Output "HTTP 200 http://localhost:$path"
  }
  $listeners = Get-NetTCPConnection -LocalPort 8000,3000 -State Listen
  Write-Output "Backend listener PID $(($listeners | Where-Object LocalPort -eq 8000).OwningProcess); frontend listener PID $(($listeners | Where-Object LocalPort -eq 3000).OwningProcess)"
} catch {
  foreach ($process in $processes) {
    if (!$process.HasExited) { Stop-Process -Id $process.Id }
  }
  throw
} finally {
  foreach ($name in $saved.Keys) {
    [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process')
  }
}
