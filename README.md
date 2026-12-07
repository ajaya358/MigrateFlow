# MigrateFlow

### Legacy Data Migration & Integration Platform

**Extract. Normalize. Integrate.**

MigrateFlow is a Dockerized data migration solution developed for the SHC Technologies technical assessment. It transforms legacy patient CSV records into validated, normalized data and delivers them to a REST API through a resilient integration pipeline.

The standalone Python ETL engine is the primary assessment deliverable. An additional Next.js dashboard provides an interactive interface for reviewing, executing, and monitoring migrations.

Hosted demo: [MigrateFlow reviewer sign-in](https://migrate-flow-gold.vercel.app/login) · [API documentation](https://migrateflow-demo.onrender.com/docs) · [API health](https://migrateflow-demo.onrender.com/health)

The hosted console uses a dedicated reviewer account. See the [reviewer access procedure](docs/deployment.md#reviewer-authentication) for provisioning and local testing.

---

## Key Features

### Data Extraction and Transformation

- Legacy CSV extraction and validation
- Multiple date format normalization to ISO 8601
- Patient deduplication using the latest modification timestamp
- Currency and account balance normalization
- Missing contact information handling
- Malformed CSV row recovery
- Normalized CSV and JSON exports

### Resilient REST API Integration

- Bearer token authentication
- Configurable API endpoint
- Maximum 100 records per request
- Maximum 5 requests per second
- Exponential backoff for transient failures
- HTTP 429 and 5xx retry handling
- HTTP 400 failure reporting and continuation
- Partial success and uncertain outcome handling
- Structured migration reports

### Deployment and Operations

- Standalone command-line ETL execution
- Production multi-stage Docker image
- Non-root container execution
- Environment-based configuration
- Docker Compose orchestration
- Automated verification scripts
- Interactive migration dashboard
- Synthetic-data-only public demo mode

---

## Architecture

```mermaid
flowchart TD
    A[Legacy Patient CSV] --> B[CSV Extraction]
    B --> C[Validation and Normalization]
    C --> D[Patient Deduplication]
    D --> E[Batch Processing]
    E --> F[Rate Limiter and Retry Policy]
    F --> G[SHC REST API Interface]
    G --> H[Migration Report]
    G --> I[Failed Records]
    J[Next.js Dashboard] --> K[FastAPI Backend]
    K --> B
    L[Standalone CLI] --> B
```

The standalone CLI and web application share the same ETL engine, ensuring consistent transformation and migration behavior.

The CLI can operate independently without the frontend or FastAPI server.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI |
| Data Processing | Python ETL Pipeline |
| API Integration | REST API, Bearer Authentication |
| Containerization | Docker, Docker Compose |
| Backend Testing | pytest, Ruff |
| Frontend Testing | Unit Tests, Playwright |
| CI | GitHub Actions |
| Cloud Deployment | Render and Vercel configuration |

---

## Assessment Requirements

| Task | Implementation |
|---|---|
| Task 1 — Data Extraction and Transformation | CSV validation, date normalization, numeric conversion and deduplication |
| Task 2 — REST API Integration | Authentication, batching, rate limiting, retries and failure reporting |
| Task 3 — Containerization | Multi-stage Docker build, non-root runtime and environment configuration |
| Task 4 — Client Communication | Deployment instructions, data quality observations and recommendations |

All four assessment tasks were verified during local engineering and Docker runtime testing using the bundled SHC simulator.

See [Assessment Mapping](docs/assessment-mapping.md) for detailed requirement coverage.

---

## Quick Start

### Prerequisites

- Python 3.12
- Node.js 24
- Docker Desktop or Docker Engine
- Git

Docker is required for containerized execution. Python and Node.js are required for local development.

### 1. Clone the Repository

```bash
git clone https://github.com/ajaya358/MigrateFlow.git
cd MigrateFlow
```

### 2. Run Locally on Windows

From the repository root:

```powershell
.\scripts\setup.ps1
.\scripts\start.ps1
```

### 3. Run Locally on Linux or macOS

```bash
bash scripts/setup.sh
bash scripts/start.sh
```

### Application URLs

| Service | URL |
|---|---|
| Web Dashboard | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |
| Health Check | http://localhost:8000/health |

---

## Standalone Docker Execution

The standalone ETL container is the primary on-premises deployment option.

### Build the Image

```bash
docker build -t migrateflow-etl:1.0.0 .
```

### Execute an Offline Dry Run

Run from the repository root in PowerShell:

```powershell
$inputDir = (Resolve-Path './data/input').Path

$outputDir = (New-Item -ItemType Directory -Force './data/output/docker-dry-run').FullName

docker run --rm --network none `
  --mount "type=bind,source=$inputDir,target=/data,readonly" `
  --mount "type=bind,source=$outputDir,target=/output" `
  migrateflow-etl:1.0.0 --dry-run
```

The dry run performs extraction, validation, normalization, and deduplication without sending external API requests.

### Verify Docker Integration

```powershell
.\scripts\verify-docker.ps1
```

The verification script exercises offline execution, successful HTTP ingestion, HTTP 400 rejection, and transient failure recovery using an isolated simulator.

For authenticated migration configuration and additional execution instructions, see the [Deployment Guide](docs/deployment.md).

---

## Sample Migration Results

The original assessment dataset is available at:

`data/input/patients.csv`

| Metric | Result |
|---|---:|
| Source records | 9 |
| Normalized records | 7 |
| Duplicate records removed | 2 |
| Malformed rows repaired | 1 |
| Validation failures | 0 |
| Accepted records in successful simulation | 7 |
| Rejected records in successful simulation | 0 |

The original input CSV remains unchanged during migration.

---

## Docker Verification

The standalone ETL image was successfully built and executed using Docker Desktop with a Linux container runtime.

| Verification | Result |
|---|---|
| Multi-stage image build | Passed |
| Non-root execution | Passed |
| Read-only input mount | Passed |
| Writable output mount | Passed |
| Offline dry run | Passed |
| Authenticated HTTP migration | Passed |
| HTTP 400 failure handling | Passed |
| HTTP 503 retry recovery | Passed |
| Full-stack Docker Compose smoke test | Passed |

Verified image: `migrateflow-etl:1.0.0`

Runtime user: `10001:10001`

Verified image size: approximately 197 MB.

---

## Testing and Quality Assurance

The project includes automated tests for data transformation, API integration, retry behavior, batching, rate limiting, and frontend workflows.

Verified engineering results:

| Verification | Result |
|---|---|
| Backend automated tests | 75 passed |
| Backend code coverage | 93% |
| Frontend unit tests | 5 passed |
| Playwright end-to-end tests | 6 passed |
| Authenticated Playwright end-to-end tests, local production build | 7 passed |
| Hosted authenticated Playwright end-to-end tests | 7 passed |
| Large dataset verification | 601 records |
| Backend linting | Passed |
| Frontend type checking | Passed |
| Frontend production build | Passed |
| Docker runtime verification | Passed |

See the [Testing Guide](docs/testing.md) for detailed test commands and verification results.

---

### Continuous Delivery

GitHub Actions runs backend, frontend, and Docker checks for pushes to `main` and pull requests targeting `main`. The [continuous delivery guide](docs/deployment.md#continuous-delivery) covers the hosting triggers, production checks, and verification of an automatic release.

## Security and Data Privacy

- API credentials are supplied through environment variables.
- Secrets are not intentionally embedded in container images.
- The standalone ETL container runs as a non-root user.
- Input files can be mounted as read-only.
- File uploads are validated and size-limited.
- CSV exports include formula injection protections.
- Public demo mode is restricted to synthetic sample data.
- Generated migration artifacts and local environment files are excluded from Git.

The public demonstration is not intended for processing real patient information.

See the [Security Guide](docs/security.md) for security controls and limitations.

---

## Project Structure

```text
MigrateFlow/
├── .github/
│   └── workflows/
├── backend/
│   ├── app/
│   │   ├── etl/
│   │   ├── integrations/
│   │   └── services/
│   ├── mock_shc/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app/
│   ├── components/
│   ├── lib/
│   ├── tests/
│   └── Dockerfile
├── data/
│   ├── input/
│   └── output/
├── docs/
├── infrastructure/
│   └── docker/
├── scripts/
├── Dockerfile
├── render.yaml
├── client_communication.md
├── .dockerignore
├── .gitignore
└── README.md
```

---

## Documentation

| Document | Description |
|---|---|
| [Architecture](docs/architecture.md) | System design and data flow |
| [Assessment Mapping](docs/assessment-mapping.md) | Requirement coverage |
| [API Contract](docs/api-contract.md) | Integration assumptions and API behavior |
| [Deployment Guide](docs/deployment.md) | Local and container deployment |
| [Testing Guide](docs/testing.md) | Test execution and verification |
| [Security Guide](docs/security.md) | Security controls and limitations |
| [Implementation Status](docs/IMPLEMENTATION_STATUS.md) | Engineering verification status |
| [Client Communication](client_communication.md) | Client-facing technical communication |

---

## Known Limitations

- The actual SHC API contract and authorized credentials were not provided.
- REST integration has been verified against the bundled local simulator, not the live SHC production API.
- The public demo uses bounded in-memory migration history.
- Production integration requires an authorized endpoint, credentials, and confirmation of the API payload and acknowledgment contract.
- Real patient data must only be processed within an appropriately authorized and secured environment.

---

## Assessment Deliverable

Developed as a technical assessment submission for SHC Technologies.

**Author:** A. Jayaram

**GitHub:** [ajaya358](https://github.com/ajaya358)
