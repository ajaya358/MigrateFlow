# MigrateFlow

Enterprise Legacy Data Integration Platform

Extract. Normalize. Integrate.

SHC Technologies technical assessment for migrating GlobalHealth Corp’s legacy patient export. The standalone Python CLI is the primary deliverable. The Next.js console provides an interactive demonstration using the same ETL engine.

## Quick start

Install Python 3.12 and Node.js 24 for the console. From the repository root in PowerShell:

```powershell
.\scripts\setup.ps1
.\scripts\start.ps1
```

On Linux or macOS, use `bash scripts/setup.sh` and `bash scripts/start.sh`. Setup installs into `backend/.venv` and `frontend/node_modules`. Startup checks both ports, builds the local production bundle when needed, and runs the in-process SHC simulator. Logs are under `.runtime/logs`.

For the standalone CLI, run from the repository root:

```powershell
python -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements-cli.txt -c backend/constraints.txt
Set-Location backend
.\.venv\Scripts\python.exe -m app.cli --dry-run --output ../data/output/dry-run
```

On Linux or macOS, use `python3.12` and `.venv/bin/python` from `backend`. Dry run requires no token or network. Supply `--input PATH` to select another CSV and `--batch-size N` to override the batch setting. Exit codes are 0 for completed, 1 for configuration/file/fatal CSV errors, and 2 for failed or partial results with artifacts.

| Verified sample | Count |
| --- | ---: |
| Source records | 9 |
| Normalized patients | 7 |
| Duplicates removed | 2 |
| Unquoted balance repairs | 1 |
| Validation failures | 0 |
| Accepted by loopback mock | 7 |

The CLI writes `normalized_records.json`, `failed_records.json`, and `migration_report.json`. See [implementation status](docs/IMPLEMENTATION_STATUS.md) for verification and outstanding deployment checks.

## Try the console

With Docker, run `docker compose -f infrastructure/docker/docker-compose.yml up --build` from the repository root and open [the console](http://localhost:3000). After running setup, you can also start the services separately for development:

```powershell
# Terminal 1, from the repository root
Set-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --no-access-log
```

```powershell
# Terminal 2, from the repository root
Set-Location frontend
$env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8000'
npm.cmd run dev
```

Open **New migration**. **Use sample dataset** imports the original synthetic assessment CSV in one click. **Upload CSV file** lets you browse or drag in a UTF-8 patient CSV, inspect its name and size, then select **Import and validate**. Use the same eight columns, with blank values permitted for email and phone.

- **Download raw sample CSV** returns the original source bytes, including the intentional formatting issues, missing values, and duplicate records.
- **Download normalized CSV** exports cleaned, validated, and deduplicated records as `normalized_patients.csv` from Review or Patient records before API execution, and from Results afterward. Formula-like text is escaped for spreadsheets. Missing contacts become empty CSV cells, and balances remain numeric.
- **Migration report** records processing and execution outcomes, including destination acceptance, failures, and retries when ingestion runs. The existing JSON downloads remain available alongside the CSV.

The local startup scripts and loopback Compose stack enable custom CSV uploads and send requests through the SHC client to the simulator. For a manually started backend, set `APP_ENV=local`, `DEMO_MODE=true`, and `ALLOW_CUSTOM_UPLOADS=true` for the same profile. The public production demo accepts the bundled synthetic sample only and rejects direct custom upload requests. [Swagger](http://localhost:8000/docs) and [health](http://localhost:8000/health) are served by FastAPI.

See [screenshots](docs/screenshots/README.md) from the verified local build.

For standalone HTTP ingestion, start `uvicorn mock_shc.main:app --port 8001` from `backend`, set `SHC_API_URL=http://127.0.0.1:8001/v1/patients` and `SHC_API_TOKEN=local-demo-token` in the CLI process, and omit `--dry-run`.

## Architecture

```mermaid
flowchart LR
  CSV[Legacy CSV] --> ETL[Extract, normalize, deduplicate]
  CLI[Standalone CLI] --> ETL
  UI[Next.js console] --> API[FastAPI jobs]
  API --> ETL
  ETL --> C[HTTPX SHC client]
  C --> DEST[Configured REST endpoint or SHC mock]
  ETL --> REPORT[JSON artifacts and summary]
```

Python 3.12, Pydantic, the standard CSV parser, and HTTPX implement the engine. FastAPI/Uvicorn serve the console API and simulator. The UI uses Next.js, strict TypeScript, Tailwind CSS, Lucide and TanStack Table. GitHub Actions covers backend, frontend and standalone Docker checks.

## Processing rules

- Required headers appear once. UTF‑8 and UTF‑8 BOM are accepted. For the exact known column order, extra fields are rejoined only inside the balance position when grouped currency and the final timestamp validate. Quoted commas use the standard parser.
- DOB accepts `YYYY-MM-DD`, `MM/DD/YYYY`, and `DD-MM-YYYY`. In slash-formatted dates, `07/04/1988` means July 4. Whitespace-only email and phone become null. Phones remain strings.
- Dollar and euro symbols and valid thousands separators are removed. Decimal parsing preserves negative values before conversion to a finite API float. The assessment specifies no foreign exchange conversion.
- The newest timezone-aware instant wins. The later source line wins a tie. An identifiable invalid winner with a valid timestamp withholds older versions and records the conflict. Invalid timestamps cannot be ordered and are reported as validation failures.
- Patients are submitted in patient ID order in batches of up to 100. The rolling one-second limiter includes initial requests and retries. Bounded exponential backoff adds jitter. Retry-After can lengthen the delay. A server-requested wait above the configured maximum terminates retries.
- A 400 rejects the batch and processing continues. A 401 or 403 stops further requests. Timeout or 5xx exhaustion and contradictory acceptance counts can leave delivery uncertain. Failure records identify the patient, source row and batch where known. Reconcile uncertain outcomes before re-running against a live API. Batch semantics and idempotency require confirmation from SHC.

## Configuration

Pass variables into the shell or use Docker `--env-file`. The Python process reads its environment directly.

| Variable | Default and purpose |
| --- | --- |
| `SHC_API_URL`, `SHC_API_TOKEN` | Assessment endpoint and empty token. Live ingestion requires operator-supplied credentials. |
| `CSV_PATH`, `OUTPUT_DIR` | Host defaults are `data/input/patients.csv` and `data/output`. Standalone container paths are `/data/patients.csv` and `/output`. |
| `BATCH_SIZE`, `RATE_LIMIT_PER_SECOND` | 100 records, 5 requests per second. |
| `MAX_RETRIES`, `RETRY_BASE_DELAY`, `RETRY_MAX_DELAY`, `REQUEST_TIMEOUT` | 2 retries, 0.25 s, 5 s, and 5 s. |
| `MAX_UPLOAD_SIZE`, `MAX_RECORDS` | 2,000,000 bytes and 10,000 records. |
| `APP_ENV`, `DEMO_MODE` | `local`, `true`. Web production requires the synthetic demo profile. |
| `ALLOW_CUSTOM_UPLOADS` | `false` by default. Local startup enables it with the SHC simulator. Web production blocks uploads regardless of this value. |
| `ALLOWED_ORIGINS`, `PORT` | `http://localhost:3000`; backend Docker defaults to port 8000 and honors a host-supplied port. |
| `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_GITHUB_URL` | Frontend build-time API base URL and optional repository URL. |

## Docker and tests

```powershell
docker build -t migrateflow-etl:1.0.0 .
docker run --rm --network none migrateflow-etl:1.0.0 --dry-run
docker compose -f infrastructure/docker/docker-compose.yml config --quiet
docker compose -f infrastructure/docker/docker-compose.yml logs -f
docker compose -f infrastructure/docker/docker-compose.yml down
```

Use [deployment instructions](docs/deployment.md) to retain CLI artifacts, mount client data, target the separate mock, and configure optional hosting. Run `./scripts/verify.ps1` or `bash scripts/verify.sh` for local lint, tests, coverage, and production build. See [test instructions](docs/testing.md) for the live browser checks.

## Assessment and source layout

| Path | Contents |
| --- | --- |
| `backend/app` | CLI, shared ETL, SHC client and web API |
| `backend/mock_shc`, `backend/tests`, `backend/.venv` | Simulator, tests, and local Python environment |
| `frontend` | Next.js app, browser tests, and Node dependencies |
| `infrastructure/docker` | Local Compose orchestration |
| `data/input`, `data/output` | Exact synthetic sample and ignored migration artifacts |
| `docs`, `scripts`, `.github` | Documentation, setup and CI |

[Requirement coverage](docs/assessment-mapping.md) · [Architecture](docs/architecture.md) · [API contract](docs/api-contract.md) · [Security](docs/security.md) · [Client email](client_communication.md) · [Interview guide](docs/interview-guide.md)

Demo sessions use bounded in-memory jobs and one web worker. Keep custom uploads on loopback or within an authorized environment with access controls. An authorized local backend can use `DEMO_MODE=false` with operator-provided SHC configuration. The payload and acknowledgment model are assumptions verified against the bundled simulator. See the API contract for live integration prerequisites.
#   M i g r a t e F l o w  
 