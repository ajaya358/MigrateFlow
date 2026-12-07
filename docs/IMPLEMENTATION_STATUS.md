# MigrateFlow implementation status

## Completed

- [x] Preserved the sample CSV exactly, including the unquoted Jane Smith amount.
- [x] Implemented and verified the independent ETL CLI, sample dry run and loopback mock ingestion.
- [x] Implemented and tested the demo API lifecycle, scenario isolation, bounded jobs, upload restrictions and session-owned downloads.
- [x] Implemented the Next.js workflow and verified frontend checks, production build, and browser success and rejection flows.
- [x] Added environment templates, lockfiles, Dockerfiles, Compose, Render Blueprint, CI, and evaluator and client documentation.
- [x] Relocated project files and updated setup, startup, verification, and deployment references.
- [x] Build and verify the standalone ETL image on Docker Desktop.
- [x] Build and verify the optional full-stack Compose demo with isolated ports.
- [ ] Run the published GitHub workflow and verify provider previews after authorized submission.

## Verification in this workspace

| Command or check | Result |
| --- | --- |
| Python and Node discovery | Python 3.12.14 via the bundled runtime, Node 24.22.1, npm 11.19.1, Git 2.56.0 |
| `python -m pip install -r backend/requirements-dev.txt` | Installed dependencies in `backend/.venv` |
| `python -m ruff check .` in `backend` | Passed |
| `python -m pytest --cov=app --cov=mock_shc --cov-report=term` in `backend` | 36 passed, 90% statement coverage. Starlette emitted a test-client dependency deprecation warning. |
| `python -m app.cli --dry-run --output ../data/output/dry-run` from `backend` | Exit 0, zero requests |
| `python -m app.cli --output data/output/mock-run` from root with backend on PYTHONPATH and loopback mock on port 8001 | Exit 0, one HTTP 200 batch, seven accepted |
| Live demo API fault scenarios | HTTP 400 exported seven failed records. HTTP 429 and 503 each retried once, then returned 200 and accepted seven. Partial success returned 400 then 200, with four rejected and three accepted. |
| `scripts/setup.ps1` | Installed from the locked manifests. A second run reused both dependency installations. |
| `npm run lint`, `npm run typecheck`, `npm test` | Passed, four unit tests |
| `npm run build` | Passed with webpack and a local API base URL. Next.js generated nine static entries including the favicon and framework routes. |
| `npm run smoke -- migration.spec.ts` | Four Playwright tests passed against the production bundle, live local backend, and simulator |
| `npm run smoke -- local-upload.spec.ts` | One Playwright test passed in local-upload mode at 390 px. Covers mobile navigation, invalid file, file picker, dry run, and drag-and-drop. |
| Desktop | All six existing screenshots retained byte-for-byte. See the [screenshot index](screenshots/README.md). |
| `.runtime/docker-compose-windows-x86_64.exe -f infrastructure/docker/docker-compose.yml config --quiet` | Passed with Docker Compose v2.39.4. Resolved paths for all three service builds were checked. |
| Local production launch | Console on port 3000 and health and Swagger on port 8000 returned HTTP 200 from a separate process. Both services were left running. |
| Source review | No assessment PDF was found. Requirement traceability used the original implementation brief. Exact sample compared with the brief. Secret-pattern scan found no matches in project source. The workspace was supplied without a Git repository. |

## Final code audit

- Jobs become visible in the list after validation. Record and report reads return a controlled conflict when their data is still being prepared.
- Session and job API responses prevent caching. Config rejects malformed Bearer credentials before building an HTTP request.
- The mock rate window uses a consistent deadline comparison. The unused multipart dependency was removed because local CSV uploads use a bounded request body.
- The partial-success scenario sends the first batch through actual mock HTTP 400 handling, then confirms later batches proceed.

## Structure refactor

- The sample moved to `data/input/patients.csv`; the CSV hash is unchanged. Migration reports moved to `data/output`, and service logs moved to `.runtime/logs`.
- Compose moved to `infrastructure/docker/docker-compose.yml`. The standalone ETL Dockerfile remains at the root, and Render's Blueprint remains there for default discovery.
- A fresh Python 3.12.14 environment was installed in `backend/.venv`. The obsolete root environment was removed after backend and local-upload regression tests passed. Frontend dependencies remain in `frontend/node_modules`.
- The root environment example was split across the backend and Compose examples. Frontend settings remain in its own example.
- Regression matched the baseline of 36 backend tests, 90% coverage, four frontend unit tests, five Playwright tests and a successful production build. Bash scripts passed syntax checks on Windows Git Bash. Native Linux and macOS startup were not exercised.

## Verified synthetic run

| Raw | Normalized | Duplicates removed | Repaired rows | Validation failures | Submitted | Accepted | Rejected | Uncertain |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 9 | 7 | 2 | 1 | 0 | 7 | 7 | 0 | 0 |

The actual run wrote `data/output/mock-run/normalized_records.json`, `failed_records.json`, and `migration_report.json`. The failed-record artifact contains an empty JSON array. Output directories are ignored by Git.

## Run locally

Run `scripts/setup.ps1` and `scripts/start.ps1` on Windows, or `bash scripts/setup.sh` and `bash scripts/start.sh` on Linux or macOS. Startup checks the ports, builds a local bundle when needed, verifies console, health and Swagger endpoints, and leaves both servers running. Development commands are in the [README](../README.md).

## Outstanding verification and limits

Hosted deployment and a remote CI run require an authorized repository and provider accounts. Follow the [submission and deployment guide](deployment.md).

The live SHC API requires its contract and credentials. The demo uses a single backend process and expiring memory-only jobs. A real-data deployment requires organizational access controls and a plan for reconciliation and retention.

## Frontend dependency security remediation

Next.js and its ESLint configuration now use 16.5.0. Next.js resolves PostCSS 8.5.23 and Sharp 0.35.6. After a clean `npm ci`, both `npm audit` and `npm audit --omit=dev` exited 0 with zero critical, high, moderate, or low findings. The previous scans each reported one critical and two high package findings. See the [dependency remediation report](dependency-security.md) for the exact advisory IDs, affected ranges, dependency paths, and applicability.

The security pass also reran backend Ruff and all 36 backend tests at 90% coverage. Docker Compose configuration passed.

Frontend lint, type checking, four unit tests and the production build passed with Next.js 16.5.0. The version-aligned lint configuration prompted switching the existing internal navigation from `window.location.assign` to Next.js routing. Five Playwright tests passed against the upgraded production bundle, covering demo ingestion, exports, retries, rejection, partial success and local upload. The built standalone bundle loaded Sharp 0.35.6 successfully.

Both services were restarted using `scripts/start.ps1`. The console on port 3000 and backend health and Swagger endpoints on port 8000 returned HTTP 200 and were left running. No GitHub push or deployment was performed.

## CSV import and console UX

The original upload handler and shared ETL now serve both the sample action and the local browse or drag-and-drop workflow. Local startup enables custom CSVs while retaining the SHC simulator. Production remains sample-only. A separate production-profile check verified HTTP 403 for custom upload even when the upload flag was supplied, and verified a byte-identical sample download.

| Live API verification | Source rows | Normalized | Duplicates removed | Repairs | Validation failures | Accepted by mock |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original assessment CSV | 9 | 7 | 2 | 1 | 0 | 7 |
| Extended synthetic upload | 13 | 8 | 3 | 1 | 2 | 8 |

The synthetic upload added a newer duplicate, an invalid date, and an invalid balance. The newer valid record was retained, missing contact values remained null, and both invalid records appeared in the failure artifact. The original CSV hash is unchanged.

Backend Ruff and 40 tests passed with 91% coverage. Frontend lint, TypeScript, five unit tests, six Playwright tests and the production build passed. Both npm audit scopes reported zero known findings. The updated Compose configuration passed validation. The local console, health and Swagger endpoints returned HTTP 200 after restart, and both services were left running.

The screenshots show the local import controls, public restrictions, and custom results alongside the updated console workflow. See the [screenshot index](screenshots/README.md).

## Filename and CSV export polish

The upload filename allowlist now includes parentheses so browser-generated names such as `patients (1).csv` work. Filenames stay job metadata. Tests cover ordinary names, uppercase extensions, traversal and path separators, control characters, incorrect extensions, and the existing upload size limit. The public production profile still returned HTTP 403 for a numbered custom upload.

The raw sample download matches the original bytes, including the malformed source row. The session-owned normalized CSV is available after validation, before any destination call, in Review and Patient records. Results offers it alongside the three existing JSON artifacts. Formula-like text is escaped for spreadsheets. The original source and JSON values are unchanged.

An independent live download after importing the original file as `patients (1).csv` parsed as eight columns and seven unique patient rows. The preview reported nine source rows, two duplicates removed, one malformed row repaired, zero validation failures and zero accepted before execution. The export contained the latest P-1001 and P-1003 values, Jane Smith’s recovered 1250.00 balance and ISO date, Bob Brown’s 2450.75 balance, and Evan Wright’s numeric -15.00. The custom CSV integration test also verified Unicode, embedded commas, double quotes and line breaks, and an unrounded negative balance.

Ruff and 61 backend tests passed with 92% coverage. Frontend lint, TypeScript, five frontend unit tests, the production build and six Playwright tests passed. Both npm audit scopes reported zero known findings. The browser verified real raw and normalized downloads, including the custom export with eight patient rows. The screenshots were refreshed, and the local console, health and Swagger endpoints returned HTTP 200 after restart. Both services were left running.

## Phase 7 engineering verification

- Ruff and 71 backend tests passed with 93% coverage. Frontend source and dependencies were unchanged, so the previous frontend and browser results remain the baseline.
- Deterministic transport tests sent 601 distinct records as six batches of 100 and one of one. All 601 were confirmed accepted, with no duplicate IDs or losses on the normal path. The retry path sent nine attempts across the same seven batches, including both retries within the five-per-rolling-second ceiling.
- Standalone CLI subprocesses used actual HTTP POST requests to the loopback simulator, independent of the web console. They verified the configured URL, Bearer authentication and JSON contract, success, all-batch 400 rejection, 429/503 recovery, and actual socket read-timeout exhaustion. Failure artifacts retained patient, batch and original source row. CLI exit codes 0, 1 and 2 were verified.
- Retry-After no longer shortens exponential backoff. A contradictory acceptance count now leaves delivery uncertain rather than counting the entire batch as accepted. Failed and skipped ingestion entries carry the retained source row for recovery.
- Standalone Dockerfile and Compose static checks passed, including referenced build files, the minimal CLI requirements, UID/GID 10001 and the CLI entrypoint. Container execution was deferred to Phase 8.
- The active local console and backend were kept running. The new code was tested in separate processes to preserve the active session's in-memory jobs. It will be loaded by the next backend restart.

The [assessment matrix](assessment-mapping.md) records Task 1 through Task 4. No external SHC request was made. Live integration still depends on the actual destination contract and authorized credentials.

## Phase 8 Docker verification

Docker Engine 29.10.1 on `desktop-linux` reported `linux/amd64`. The canonical multi-stage build produced `migrateflow-etl:1.0.0` at 196,731,523 bytes according to Docker image inspection. The build context transfer on the first build was 46.80 kB. Runtime probing confirmed UID/GID `10001:10001`, entrypoint `python -m app.cli`, no embedded API token configuration, and absence of FastAPI, Uvicorn, pytest and Ruff in the CLI image.

| Container run | HTTP events | Exit | Accepted | Rejected | Uncertain | Retries |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Dry run with networking disabled | None | 0 | 0 | 0 | 0 | 0 |
| Simulator success | 200 | 0 | 7 | 0 | 0 | 0 |
| Simulator rejection, three batches | 400, 400, 400 | 2 | 0 | 7 | 0 | 0 |
| Simulator transient failure | 503, 200 | 0 | 7 | 0 | 0 | 1 |

All four runs read 9 source rows, produced 7 normalized records, removed 2 duplicates, repaired 1 malformed row, and had 0 validation failures. The dry run submitted zero records. The container observed a read-only input mount and a writable output mount. The report was owned by UID 10001 with mode `0600` inside the container, and all JSON outputs were readable from Windows. The original CSV SHA-256 was unchanged. Every failed entry in the 400 run includes the original retained source row, patient ID, batch ID and status.

Run `.\scripts\verify-docker.ps1` in PowerShell 7 to reproduce the build and scenario checks. The recorded JSON artifacts are under `data/output/migrateflow-verify-9a9c96c0`. The simulator uses an internal Docker network and synthetic credentials. Live SHC integration remains unverified.

Compose v5.8.1 built and started all three services in an isolated project. The mock stayed on the internal network. On loopback ports 13000 and 18000, Chrome loaded the production Next.js console, checked the latest FastAPI health and Swagger endpoints, and ran one sample migration with 7 accepted and 0 rejected. The browser verified all three JSON artifacts and the normalized CSV. The frontend runtime environment contained no SHC credential variable. Only the isolated verification containers and network were stopped and removed.

The original local ports 3000 and 8000 were not listening when checked. They were left untouched. Phase 8 used one targeted browser smoke and retained the Phase 7 regression baseline rather than repeating the full suites. No application or Dockerfile changes were needed. The original assessment engineering checks are complete against the local simulator and Windows Docker Desktop.

## Phase 9 pre-submission audit

- Fixed three reliability issues in the implementation under review. Invalid declared JSON acknowledgments remain uncertain. Rows withheld after a newer invalid record appear once in validation results. Expired job links offer a fresh import, and job details are keyed to the current job so stale results cannot appear under another job's summary.
- A fresh source-only copy ran `scripts/setup.ps1`, `scripts/verify.ps1`, and `scripts/start.ps1` on Windows with Python 3.12 and Node.js 24. The copy reused package download caches and contained no prebuilt app, Node dependency directory or Python virtual environment. Ruff passed, 72 backend tests passed at 93% coverage, and the standalone dry run passed. Frontend lint, TypeScript, five unit tests, the production build and six Playwright tests passed.
- Browser checks covered desktop and mobile flows, keyboard navigation at 768 px, and the expected import and download flows. The tablet smoke observed no horizontal page overflow or JavaScript console errors. The temporary audit services were stopped.
- Compose configuration passed. The existing `migrateflow-etl:1.0.0` and rebuilt `migrateflow-etl:phase9-audit` both passed offline dry runs. The rebuilt image read the Windows input mount and wrote the expected report to a fresh output directory. Phase 8 remains the evidence for the full Docker HTTP scenarios and isolated Compose browser migration.
- The original CSV SHA-256 remained `b351d5d7f0fdf8ab128b36851c7c5ec8a44f2ec4878f27933f557f9377184bc6`. The dry run reproduced 9 source rows, 7 normalized records, 2 duplicates removed, 1 repaired row and 0 validation failures. The test suite covered retained source rows, value normalization, export safety, and outcome accounting.
- Both npm audits reported zero known findings. A targeted scan of local Git refs found no matching credential patterns or historical generated/private paths. No ignored files were tracked. A local production-profile probe accepted the configured HTTPS Origin, denied a foreign origin and custom uploads, and completed a synthetic migration and export. npm audit does not cover Python packages, container OS packages or runtime configuration.
- No P0 blockers were found for the original assessment. The [assessment mapping](assessment-mapping.md) records Tasks 1–4, and [deployment settings](deployment.md#optional-hosted-demonstration) require the final Render and Vercel URLs. Hosted behavior and live SHC integration remain unverified. Job history is temporary, whole-batch acknowledgment follows the documented assumed contract, and native Linux or macOS developer startup was not exercised in this audit.
## Phase 10 hosted verification

The hosted demo runs on Vercel Hobby with a Render Free API in Singapore. The GitHub Actions run for `618923d` passed all three jobs and both hosts deployed that commit automatically. Vercel showed checks running before the release became current. [Console](https://migrate-flow-gold.vercel.app/) · [Health](https://migrateflow-demo.onrender.com/health) · [API docs](https://migrateflow-demo.onrender.com/docs)

- Hosted Playwright passed 6 tests covering sample validation and ingestion, partial success, HTTP 400 rejection, HTTP 429 and 503 recovery, retry exhaustion, expired-link recovery, and responsive overview checks at 390, 820, and 1440 pixels. The responsive check captured no browser console errors.
- The raw sample CSV matched the repository fixture. The normalized CSV contained seven patient records, and the three JSON artifacts downloaded. The API reported nine source records, two duplicates removed, one malformed row repaired, and zero validation failures.
- The exact Vercel origin passed CORS preflight. An unapproved origin was denied, and custom CSV upload returned HTTP 403. Hosted ingestion exercised the synthetic SHC simulator.
- The healthy release remained current while the verification deployment ran checks. A deliberately failing production build and a controlled cold-start measurement were outside this verification.

## Phase 11 reviewer authentication

The reviewer login and FastAPI session protection are implemented. Local verification passed Ruff, 75 backend tests at 93% coverage, ESLint, TypeScript, five frontend unit tests, and the production Next.js build. Docker Compose validated and the canonical standalone Docker image completed a dry run with nine source records, seven normalized records, two duplicates removed, and zero validation failures.

Seven authenticated Playwright checks passed on the local production build and on the hosted release. They cover sign-in, generic invalid-credential errors, keyboard navigation, same-origin request enforcement, expired-session handling, logout, responsive layouts, synthetic migration, retries, and CSV and JSON downloads. The six original unauthenticated local checks passed separately, including custom CSV upload.

GitHub Actions passed all three jobs for `6373c27`. Render recorded a live automatic deployment, and Vercel promoted the same commit to the existing production domain with all three deployment checks passed. [GitHub Actions](https://github.com/ajaya358/MigrateFlow/actions/runs/47732922120) · [Render release](https://dashboard.render.com/web/srv-dcb0guivcj2c73biitv0/deploys/dep-dcb17vc9v7es738cl6b0) · [Vercel release](https://vercel.com/jayarams-projects-6f120295/migrate-flow/GkN3u5eH9ce5aRWfqn1BXsxoQANC)

Signed-out dashboard access redirected to `/login`. Direct requests for configuration, migration history, sample data and exports returned HTTP 401 with no-store caching. An authenticated custom upload returned HTTP 403, and replaying a signed-out session cookie returned HTTP 401. Public health and Swagger documentation returned HTTP 200. The seven public login JavaScript assets checked contained neither the reviewer password nor its verifier. The hosted synthetic sample returned nine source records, seven normalized patients, two duplicates removed, one malformed row repaired, and zero validation failures.
