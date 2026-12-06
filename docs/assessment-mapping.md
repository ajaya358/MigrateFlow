# Assessment traceability

Run backend commands from `backend` with the virtual environment active. Root-relative implementation paths are shown below.

| Task and requirement | Implementation | Tests or check | Command | Workspace verification |
| --- | --- | --- | --- | --- |
| 1. CSV parsing, size, BOM, malformed balance | `backend/app/etl/extractor.py` | `test_etl.py` | `pytest tests/unit/test_etl.py` | Passed |
| 1. Missing values, DOB, balance and UTC | `backend/app/etl/normalizer.py` | `test_etl.py` | `pytest tests/unit/test_etl.py` | Passed |
| 1. Timestamp deduplication, ties and bad winner | `backend/app/etl/deduplicator.py` | `test_etl.py` | `pytest tests/unit/test_etl.py` | Passed |
| 2. Bearer, 100-record batches, rolling rate limit | `backend/app/integrations` | `test_ingestion.py`, `test_cli_http.py` | `pytest` | Passed. Deterministic 601-record tests captured 7 normal attempts and 9 with two retries. Both respected the rolling limit. |
| 2. Exponential retries, Retry-After, 429, 5xx, timeout, 400 and auth | `backend/app/integrations`, `backend/app/etl/pipeline.py` | `test_ingestion.py`, `test_cli_http.py`, `test_workflows.py` | `pytest` | Passed with deterministic transport, real loopback HTTP and independent timeout checks. |
| 2. JSON artifacts, traceability and standalone ingestion | `backend/app/cli.py`, `backend/app/etl/reporter.py`, `backend/app/etl/pipeline.py` | `test_cli_http.py`, `test_workflows.py` | `python -m app.cli --dry-run` and `pytest tests/integration/test_cli_http.py` | Passed. Verified exit codes 0, 1 and 2. Failure artifacts identify affected batches and source rows. |
| 3. Slim Docker runtime, environment and non-root | `Dockerfile`, `backend/app/config.py` | Docker Desktop runtime verification | `scripts/verify-docker.ps1` | Passed. Verified UID/GID 10001, Windows mounts, offline dry run, and actual simulator HTTP success, rejection and retry. |
| 3. Optional Compose demo | `infrastructure/docker/docker-compose.yml` | Isolated Compose build, health checks and browser migration | `docker compose -f infrastructure/docker/docker-compose.yml up --build` with alternate loopback ports | Passed on Compose v5.8.1. Frontend, backend and mock built and started. Browser verified 7 accepted and all four downloads. |
| 4. Client communication | `client_communication.md` | Review against CLI and Docker configuration | `Get-Content ../client_communication.md` | Verified recipient, commands, credential and mount instructions, sample anomalies, and upstream remediation. |
| Assessment deliverables | `backend/`, `Dockerfile`, `README.md`, `client_communication.md`, pinned dependencies | Repository and checks | `pytest` | Included |
| Optional console | `frontend/`, `backend/app/main.py`, `backend/app/services/` | Pytest, frontend unit, Playwright | `pytest`, `npm test`, `npm run smoke` | See implementation status |
| Optional partial success and local uploads | `frontend/`, `backend/app/main.py`, `backend/app/integrations/shc_client.py` | `test_partial_migration_report_and_private_cache`, Playwright | `pytest` and the two browser suites in [testing](testing.md) | Passed |
