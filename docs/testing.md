# Testing

Run the setup script first to install dependencies in `backend/.venv` and `frontend/node_modules`. Use `scripts/verify.ps1` on Windows or `bash scripts/verify.sh` on Linux and macOS. The scripts run Ruff, Pytest with coverage, CLI dry run, ESLint, TypeScript, frontend unit tests and the Next.js production build.

For browser smoke tests, start the backend in demo mode at port 8000 and the frontend at port 3000. From `frontend` run `npx playwright install chromium` and `npm run smoke`. Set `SHC_CHROME` to use an existing Chrome binary. The tests exercise the real console API, fixture data, output download and deterministic mock responses.

Run `npm run smoke -- migration.spec.ts` for the sample workflow. Set `MIGRATEFLOW_SCREENSHOTS` to an absolute output directory to capture the six desktop scenes. To check local uploads, use the local startup script or start the backend with `APP_ENV=local`, `DEMO_MODE=true`, and `ALLOW_CUSTOM_UPLOADS=true`. Set `MIGRATEFLOW_LOCAL_UPLOAD=1` in the test shell and run `npm run smoke -- local-upload.spec.ts`. The suite checks file selection, drag-and-drop, mobile table scrolling, the dry run, and a custom synthetic migration through the mock.

From the repository root, run `.\scripts\verify-docker.ps1` in PowerShell 7 with Docker Desktop's Linux engine running. Pass `-Docker` with the Docker executable path if it is outside PATH. The script builds `migrateflow-etl:1.0.0`, checks the entrypoint and UID/GID, and verifies the offline dry run, HTTP success, HTTP 400 failure artifacts, and 503 recovery. It uses an internal Docker network for the simulator and writes each result to a fresh directory under `data/output`.

Run `docker compose -f infrastructure/docker/docker-compose.yml up --build` for the optional full stack. The Phase 8 browser smoke used a separate Compose project and loopback ports 13000 and 18000. See the [implementation status](IMPLEMENTATION_STATUS.md) for verified results.
