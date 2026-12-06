param([string]$Docker = 'docker', [string]$Context = 'desktop-linux')

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$image = 'migrateflow-etl:1.0.0'
$mockImage = 'migrateflow-verification-mock:1.0.0'
$runName = "migrateflow-verify-$([guid]::NewGuid().ToString('N').Substring(0, 8))"
$mockName = "$runName-mock"
$output = (New-Item -ItemType Directory (Join-Path 'data/output' $runName)).FullName
$fixture = (New-Item -ItemType Directory -Force (Join-Path '.runtime' $runName)).FullName
$inputDir = (Resolve-Path 'data/input').Path
$source = Join-Path $inputDir 'patients.csv'
$before = (Get-FileHash -LiteralPath $source).Hash

function Invoke-Docker {
    & $Docker --context $Context @args
    if ($LASTEXITCODE -ne 0) { throw "Docker command failed (exit $LASTEXITCODE): $($args[0])" }
}

Invoke-Docker build -t $image .
$info = (Invoke-Docker image inspect $image | ConvertFrom-Json)[0]
if ($info.Config.User -ne '10001:10001' -or
    ($info.Config.Entrypoint -join ' ') -ne 'python -m app.cli' -or
    ($info.Config.Env -match '^(SHC_API_TOKEN|MOCK_SHC_TOKEN)=')) {
    throw 'Unexpected image user, entrypoint, or embedded credential variable'
}
Write-Output "$image $($info.Size) bytes; user $($info.Config.User); entrypoint $($info.Config.Entrypoint -join ' ')"
Invoke-Docker run --rm --network none --entrypoint python $image -c 'import os, importlib.util; assert (os.getuid(), os.getgid()) == (10001, 10001); assert all(importlib.util.find_spec(x) is None for x in ("fastapi", "uvicorn", "pytest", "ruff")); print("Runtime UID/GID and dependency checks passed")'

function Verify-Run($scenario, $expectedExit, $accepted, $rejected, $retries, $batches) {
    $destination = (New-Item -ItemType Directory (Join-Path $output $scenario)).FullName
    $mounts = @(
        '--mount', "type=bind,source=$inputDir,target=/data,readonly",
        '--mount', "type=bind,source=$destination,target=/output"
    )
    $options = @('--network', 'none')
    $cliArgs = @('--dry-run')
    if ($scenario -ne 'dry-run') {
        $options = @('--network', $runName,
            '-e', "SHC_API_URL=http://${mockName}:8001/v1/patients?scenario=$scenario",
            '-e', 'SHC_API_TOKEN=local-demo-token')
        $cliArgs = if ($scenario -eq 'rejection') { @('--batch-size', '3') } else { @() }
    }
    & $Docker --context $Context run --rm @options @mounts $image @cliArgs
    if ($LASTEXITCODE -ne $expectedExit) { throw "Unexpected CLI exit for $scenario" }
    $report = Get-Content -Raw (Join-Path $destination 'migration_report.json') | ConvertFrom-Json
    $records = Get-Content -Raw (Join-Path $destination 'normalized_records.json') | ConvertFrom-Json
    $failures = Get-Content -Raw (Join-Path $destination 'failed_records.json') | ConvertFrom-Json
    $s = $report.summary
    $repairs = @($report.anomalies | Where-Object category -eq 'malformed_csv_recovery').Count
    if ($s.raw -ne 9 -or $s.normalized -ne 7 -or $s.duplicates -ne 2 -or
        $s.validation_failures -ne 0 -or $repairs -ne 1 -or @($records).Count -ne 7 -or
        $s.accepted -ne $accepted -or $s.rejected -ne $rejected -or $s.uncertain -ne 0 -or
        $s.retries -ne $retries -or $s.batches -ne $batches -or
        $s.submitted -ne ($accepted + $rejected) -or @($failures | Where-Object { $_ }).Count -ne $rejected) {
        throw "Unexpected artifacts for $scenario"
    }
    if ($scenario -eq 'rejection' -and @($failures | Where-Object {
        $_.status_code -ne 400 -or !$_.row -or !$_.batch_id -or !$_.patient_id
    }).Count) { throw 'Missing HTTP 400 traceability' }
    if ($scenario -eq 'unavailable' -and ($report.batches[0].events -join ',') -ne '503,200') {
        throw 'Expected 503 followed by HTTP 200'
    }
    Write-Output "$scenario verified; exit=$expectedExit accepted=$accepted rejected=$rejected retries=$retries batches=$batches"
    if ($scenario -eq 'dry-run') {
        Invoke-Docker run --rm --network none @mounts --entrypoint python $image -c 'import os,stat; readonly=bool(os.statvfs("/data").f_flag & os.ST_RDONLY); assert readonly; p="/output/migration_report.json"; s=os.stat(p); assert os.access(p,os.R_OK | os.W_OK); print("input read-only:", readonly, "output owner:", s.st_uid, "mode:", oct(stat.S_IMODE(s.st_mode)))'
    }
}

Verify-Run 'dry-run' 0 0 0 0 0

# Use the existing mock with a test-only selector on an internal network.
@'
from urllib.parse import parse_qs

import uvicorn

from mock_shc.main import create_mock

apps = {name: create_mock("local-demo-token") for name in ("success", "rejection", "unavailable")}


async def app(scope, receive, send):
    query = parse_qs(scope.get("query_string", b"").decode())
    scenario = query.get("scenario", ["success"])[0]
    if scope["type"] == "http":
        scope = dict(scope, headers=[*scope["headers"], (b"x-mock-scenario", scenario.encode())])
    await apps.get(scenario, apps["success"])(scope, receive, send)


uvicorn.run(app, host="0.0.0.0", port=8001, access_log=True, lifespan="off")
'@ | Set-Content -LiteralPath (Join-Path $fixture 'scenario_mock.py') -Encoding utf8

Invoke-Docker build -f backend/Dockerfile -t $mockImage .
Invoke-Docker network create --internal $runName | Out-Null
$mockStarted = $false
try {
    $mockOptions = @('--detach', '--name', $mockName, '--network', $runName,
        '-e', 'PYTHONPATH=/srv/backend', '--mount', "type=bind,source=$fixture,target=/verify,readonly")
    Invoke-Docker run @mockOptions $mockImage python /verify/scenario_mock.py | Out-Null
    $mockStarted = $true
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        & $Docker --context $Context exec $mockName python -c 'from urllib.request import urlopen; urlopen("http://127.0.0.1:8001/health", timeout=1)' 2>$null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Milliseconds 300
    }
    if (!$ready) { throw 'Mock HTTP service did not start' }
    Verify-Run 'success' 0 7 0 0 1
    Verify-Run 'rejection' 2 0 7 0 3
    Verify-Run 'unavailable' 0 7 0 1 1
    Invoke-Docker logs $mockName
} finally {
    if ($mockStarted) { & $Docker --context $Context rm -f $mockName | Out-Null }
    & $Docker --context $Context network rm $runName | Out-Null
}
if ((Get-FileHash -LiteralPath $source).Hash -ne $before) { throw 'Source CSV was modified' }
Write-Output "Source SHA-256 unchanged: $before"
Write-Output "Host artifacts: $output"
