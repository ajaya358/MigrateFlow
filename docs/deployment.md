# Deployment and submission

## On-premises CLI

### Windows Docker prerequisites

1. Enable hardware virtualization and use a supported Windows 10 or 11 release. From an elevated PowerShell, run `wsl --install`, restart when prompted, then run `wsl --update` and `wsl --version`. The Docker Desktop WSL backend requires WSL 2.1.5 or newer. [Microsoft WSL installation](https://learn.microsoft.com/en-us/windows/wsl/install) · [Docker Desktop requirements and installer](https://docs.docker.com/desktop/setup/install/windows-install/)
2. Install Docker Desktop for Windows, launch it with the WSL 2 engine, and select Linux containers. In a new PowerShell window run `docker version`, `docker info --format '{{.OSType}}'` and `docker compose version`. Verify that `docker version` shows a Server section and the OS type is `linux`.

### Build and inspect the image

Build from the repository root. The image runs as UID/GID 10001 and requires write access to the mounted output directory. On Linux, grant this UID ownership or an ACL on a dedicated output directory. On Windows Docker Desktop, ensure the host directories are accessible to Docker and apply access restrictions to the output directory where appropriate.

```powershell
docker build -t migrateflow-etl:1.0.0 .
docker run --rm --entrypoint id migrateflow-etl:1.0.0 -u
$inputDir = (Resolve-Path './data/input').Path
$outputDir = (Resolve-Path './data/output').Path
docker run --rm --network none --mount "type=bind,source=$inputDir,target=/data,readonly" --mount "type=bind,source=$outputDir,target=/output" migrateflow-etl:1.0.0 --dry-run
Get-ChildItem $outputDir -Filter '*.json'
```

Expect UID 10001 and three JSON artifacts in the mounted host directory. Use separate output directories for distinct migrations. To retain an on-premises live run, pass `--env-file .env` before the image name and omit `--dry-run`. Use your approved credentials and confirm the SHC contract before ingestion.

The Windows verification ran the dry run, successful HTTP submission, HTTP 400 rejection and HTTP 503 retry using `.\scripts\verify-docker.ps1`. It creates fresh output directories and a temporary internal Docker network for the simulator. See the [recorded outcomes](IMPLEMENTATION_STATUS.md#phase-8-docker-verification).

Application environment examples are in `backend/.env.example` and `frontend/.env.example`. To override Compose project settings, copy `infrastructure/docker/.env.example` to `infrastructure/docker/.env` and pass `--env-file infrastructure/docker/.env` before `-f`. Compose uses separate configuration from live CLI credentials.

### Standalone CLI against the separate mock

```powershell
docker compose -f infrastructure/docker/docker-compose.yml up -d --build mock-shc
docker compose -f infrastructure/docker/docker-compose.yml ps mock-shc
docker run --rm --network migrateflow_default --env SHC_API_URL=http://mock-shc:8001/v1/patients --env SHC_API_TOKEN=local-demo-token --mount "type=bind,source=$inputDir,target=/data,readonly" --mount "type=bind,source=$outputDir,target=/output" migrateflow-etl:1.0.0
```

Run the last command once the mock is healthy. The displayed token is a synthetic simulator credential. Inspect `migration_report.json` for seven accepted patients and `failed_records.json` for an empty array. To exercise container failure output, point the output mount at a fresh writable directory and pass an incorrect test token to the same command. Expect exit 2 and HTTP 401 in the failure artifact. To start and operate the console, use `docker compose -f infrastructure/docker/docker-compose.yml up --build -d`, `docker compose -f infrastructure/docker/docker-compose.yml logs -f`, and `docker compose -f infrastructure/docker/docker-compose.yml down`.

## GitHub submission

From the existing Git checkout, review the intended changes before staging. Include only source, the synthetic sample, lockfiles, Dockerfiles and documentation. Confirm that the existing `origin` points at the authorized submission repository.

```powershell
git status --short --branch
git remote get-url origin
git diff --check
# Stage the intended submission files by name before reviewing the index.
git diff --cached --stat
git diff --cached --check
git ls-files -ci --exclude-standard
```

Once GitHub Actions runs, inspect the workflow and share the repository URL and any deployment URL verified by the evaluator.

## Hosted demonstration

The production console runs on Vercel Hobby and the API runs on Render Free in Singapore. [Production console](https://migrate-flow-gold.vercel.app/) · [API health](https://migrateflow-demo.onrender.com/health) · [Swagger documentation](https://migrateflow-demo.onrender.com/docs)

| Service | Project, build and start settings | Environment |
| --- | --- | --- |
| Render | Use the repository-root `render.yaml` Blueprint. Docker runtime, repository-root context, `./backend/Dockerfile`, image's default start command and health check `/health`. The Dockerfile provides Python 3.12, installs locked requirements and binds Uvicorn to the platform-provided `PORT`. | `APP_ENV=production`, `DEMO_MODE=true`, and `ALLOWED_ORIGINS` set to the exact final Vercel HTTPS origin without a path or trailing slash. Leave `ALLOW_CUSTOM_UPLOADS` disabled. The public simulator requires no SHC credentials. |
| Vercel | Root Directory `frontend`, Framework Preset Next.js, Node.js 24.x, Install Command `npm ci`, Build Command `npm run build`, default Next.js output setting. | `NEXT_PUBLIC_API_BASE_URL=https://migrateflow-demo.onrender.com` and `NEXT_PUBLIC_GITHUB_URL=https://github.com/ajaya358/MigrateFlow`. Keep backend credentials out of `NEXT_PUBLIC_*`. |

Redeploy the frontend after changing its public API URL. The browser calls FastAPI directly across origins. There is no Vercel API proxy, so a frontend function timeout is not part of the request path. Keep preview origins out of the production allowlist unless each is intentionally authorized. After provisioning, verify Render `/health` and `/docs`, the hosted browser's CORS requests, a sample migration, and all CSV and JSON downloads.

The hosted configuration runs the simulator through the same SHC client and ASGI routes. Keep one backend process and instance because jobs and mock state are in memory. A restart, redeploy or plan-dependent spin-down clears that history, and a cold start can delay the initial API response. Choose a plan suitable for the demo and check the provider's current behavior before publishing.

[Vercel build settings](https://vercel.com/docs/builds/configure-a-build) · [Vercel environment variables](https://vercel.com/docs/environment-variables) · [Render Blueprint reference](https://render.com/docs/blueprint-spec)

## Continuous delivery

The existing GitHub Actions `CI` workflow runs for pushes to `main` and pull requests targeting `main`. Its `backend`, `frontend`, and `docker` jobs provide the checks for production delivery.

- **Render** uses the linked `main` branch and `autoDeployTrigger: checksPass`. The Blueprint watches `backend/**`, the synthetic CSV, `render.yaml`, and the root `.dockerignore`. If the existing service was created outside the Blueprint, apply the same settings to that service and keep its origin, domain, and environment variables. [Render automatic deploys](https://render.com/docs/deploys#automatic-deploys)
- **Vercel** uses the connected `migrate-flow` project, the `main` production branch, and the `frontend` root. The production Deployment Checks require `backend`, `frontend`, and `docker`. Native Git deployments can build while CI is running. The checks govern promotion to the production domain. The project skips deployments for commits that leave the root and its dependencies unaffected. [Vercel Deployment Checks](https://vercel.com/docs/deployment-checks)

Both hosts use native GitHub integrations. They require no repository deployment secrets.

Commit `618923d` verified the automatic release on both hosts. GitHub Actions passed all three jobs. Render recorded an Auto-Deploy that went live. Vercel showed Running Checks before assigning the existing production domain to the new deployment. To repeat the verification, include a harmless change under `frontend/` and one that matches the Render build filters, such as a comment in `render.yaml`. Check the same commit in GitHub Actions and both deployment histories. [GitHub CI run](https://github.com/ajaya358/MigrateFlow/actions/runs/47728438144) · [Render deployment](https://dashboard.render.com/web/srv-dcb0guivcj2c73biitv0/deploys/dep-dcb0k8kipgvc73av3mgg) · [Vercel deployment](https://vercel.com/jayarams-projects-6f120295/migrate-flow/FbC6szKaCtmbZNonsASbQ76WEQam)

To rerun the hosted Playwright suite from `frontend/`, set `MIGRATEFLOW_BASE_URL=https://migrate-flow-gold.vercel.app` and provide the reviewer password through `MIGRATEFLOW_TEST_REVIEWER_PASSWORD` in the test process. Run `npm run smoke -- reviewer.spec.ts migration.spec.ts --timeout 90000`. The hosted suite uses the bundled synthetic fixture, with custom uploads disabled.

```sh
git add .
git commit -m "Describe the changes"
git push origin main
```

## Reviewer authentication

The reviewer account is `reviewer`. Share its generated password privately. The password and its verifier belong outside the repository.

The protected release at `6373c27` passed all three GitHub Actions jobs and deployed automatically to both existing production domains. The public login remains available at `/login`. [Reviewer sign-in](https://migrate-flow-gold.vercel.app/login) · [Hosted test results](IMPLEMENTATION_STATUS.md#phase-11-reviewer-authentication)

1. On Windows, run `pwsh -File scripts/reviewer-credential.ps1 -Action Initialize` once. The helper stores the generated password under the current user's Local AppData using Windows current-user data protection.
2. Run `pwsh -File scripts/reviewer-credential.ps1 -Action CopyHash`. Add `REVIEWER_PASSWORD_HASH` to the Render service's environment with that value before rolling out the authenticated code. Clear the clipboard after pasting.
3. Keep `NEXT_PUBLIC_API_BASE_URL` set to the existing HTTPS Render origin. The Vercel server can use an explicit `MIGRATEFLOW_API_BASE_URL` override when needed. Keep Vercel system environment variables enabled so the hosted frontend requires reviewer sign-in.
4. Once CI and both hosts finish, verify that the canonical frontend opens at `/login`, the public backend health endpoint responds, and the backend returns HTTP 401 for unauthenticated operational routes.
5. Run `pwsh -File scripts/reviewer-credential.ps1 -Action CopyPassword` under the same Windows user when retrieving the password. Paste it into an approved private channel or password manager and clear the clipboard.

For an authenticated local test, supply a synthetic password verifier to FastAPI as `REVIEWER_PASSWORD_HASH` and set `REVIEWER_AUTH_ENABLED=true` on both processes. Point `MIGRATEFLOW_API_BASE_URL` and `NEXT_PUBLIC_API_BASE_URL` at the local FastAPI origin and set `REVIEWER_ORIGIN` to the exact local frontend origin. Then set `MIGRATEFLOW_TEST_REVIEWER_PASSWORD` to the matching synthetic password for Playwright. The default local console and the standalone Docker CLI require no reviewer account.
