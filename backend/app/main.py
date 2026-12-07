import asyncio
import logging
import os
import re
from collections import OrderedDict, deque
from contextlib import asynccontextmanager, contextmanager
from threading import Lock
from time import monotonic
from typing import Annotated

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, SecretStr
from starlette.concurrency import run_in_threadpool

from app.config import SAMPLE, Settings
from app.etl.reporter import ARTIFACTS, NORMALIZED_CSV, artifacts, normalized_csv
from app.integrations.mock_transport import MockTransport
from app.integrations.rate_limiter import RateLimiter
from app.integrations.shc_client import SHCClient
from app.models import BatchResult, DataAnomaly, MigrationJob, Status
from app.services.migration_service import MigrationService, new_session, owner_key
from app.services.reviewer_auth import REVIEWER, SESSION_SECONDS, ReviewerAuth
from mock_shc.main import SCENARIOS, create_mock

SESSION = re.compile(r"[A-Za-z0-9_-]{43}")
MOCK_URL = "http://in-process-shc/v1/patients"
DEMO_SCENARIOS = [*SCENARIOS, "partial"]


class RunOptions(BaseModel):
    batch_size: int | None = Field(None, ge=1, le=100)
    max_retries: int | None = Field(None, ge=0, le=5)
    dry_run: bool = False
    scenario: str = "success"


class ConfigResponse(BaseModel):
    demo_mode: bool
    uploads: bool
    rate_limit: int
    batch_size: int
    max_retries: int
    max_upload_size: int
    scenarios: list[str]
    target: str


class ReviewerCredentials(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: SecretStr = Field(min_length=1, max_length=256)


def create_app(settings=None):
    settings = settings or Settings.from_env()
    demo = settings.demo_mode
    uploads = settings.app_env == "local" and (settings.allow_custom_uploads or not demo)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    in_process = demo and (
        settings.app_env == "production"
        or os.getenv("SHC_API_EXTERNAL_MOCK") != "1"
    )
    if in_process:
        settings = settings.model_copy(update={
            "shc_api_url": MOCK_URL,
            "shc_api_token": SecretStr("local-demo-token"),
        })
    elif demo:
        if settings.shc_api_url != "http://mock-shc:8001/v1/patients":
            raise ValueError("Demo mode requires the bundled mock service")
    service = MigrationService(settings)
    auth = ReviewerAuth(settings.reviewer_password_hash.get_secret_value())
    auth_required = settings.app_env == "production" or settings.reviewer_auth_enabled
    limiter = RateLimiter(settings.rate_limit_per_second)
    mock = create_mock(settings.shc_api_token.get_secret_value()) if in_process else None
    buckets = OrderedDict()
    bucket_lock = Lock()

    @asynccontextmanager
    async def lifespan(_):
        async def sweep():
            while True:
                await asyncio.sleep(60)
                with service.lock:
                    service.cleanup()

        task = asyncio.create_task(sweep())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    app = FastAPI(title="MigrateFlow Migration Console", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_origins=[x.strip() for x in settings.allowed_origins.split(",")],
        allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-Migration-Session"],
    )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _error: RequestValidationError):
        return JSONResponse({"detail": "Request parameters or body are invalid"}, status_code=422)

    @app.middleware("http")
    async def prevent_private_caching(request: Request, call_next):
        path = request.url.path
        if auth_required and path.startswith("/api/v1/") and request.method != "OPTIONS":
            if path != "/api/v1/auth/login":
                try:
                    authorization = request.headers.get("Authorization", "")
                    request.state.reviewer_owner = auth.verify(authorization)
                except HTTPException as error:
                    return JSONResponse(
                        {"detail": error.detail}, status_code=error.status_code,
                        headers={"Cache-Control": "no-store"},
                    )
        response = await call_next(request)
        if path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @contextmanager
    def client_context(config):
        transport = MockTransport(mock) if mock else None
        with httpx.Client(
            timeout=config.request_timeout, transport=transport, trust_env=False,
        ) as http:
            yield SHCClient(config, limiter, http)

    def owner(request: Request, x_migration_session: Annotated[str, Header()] = ""):
        if auth_required:
            return request.state.reviewer_owner
        if not SESSION.fullmatch(x_migration_session):
            raise HTTPException(401, "Migration session required")
        return owner_key(x_migration_session)

    def throttle(request):
        address = request.client.host if request.client else "unknown"
        with bucket_lock:
            now = monotonic()
            calls = buckets.setdefault(address, deque())
            while calls and now - calls[0] >= 60:
                calls.popleft()
            if len(calls) >= 20:
                raise HTTPException(429, "Too many setup requests. Try again in one minute.")
            calls.append(now)
            buckets.move_to_end(address)
            if len(buckets) > 1024:
                buckets.popitem(last=False)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/v1/config", response_model=ConfigResponse)
    def config():
        return ConfigResponse(
            demo_mode=demo, uploads=uploads, rate_limit=settings.rate_limit_per_second,
            batch_size=settings.batch_size, max_retries=settings.max_retries,
            max_upload_size=settings.max_upload_size, scenarios=DEMO_SCENARIOS if demo else [],
            target="Simulated SHC API" if demo else "Configured SHC endpoint",
        )

    @app.post("/api/v1/session", status_code=201)
    def session(request: Request):
        if auth_required:
            raise HTTPException(404, "Use reviewer sign-in")
        throttle(request)
        return {"token": new_session()}

    @app.post("/api/v1/auth/login")
    def reviewer_login(credentials: ReviewerCredentials):
        if not auth_required:
            raise HTTPException(404, "Reviewer sign-in is disabled")
        token = auth.login(credentials.username, credentials.password.get_secret_value())
        return {"token": token, "expires_in": SESSION_SECONDS}

    @app.get("/api/v1/auth/status")
    def reviewer_status():
        if not auth_required:
            raise HTTPException(404, "Reviewer sign-in is disabled")
        return {"username": REVIEWER}

    @app.post("/api/v1/auth/logout", status_code=204)
    def reviewer_logout(request: Request):
        if not auth_required:
            raise HTTPException(404, "Reviewer sign-in is disabled")
        auth.logout(request.headers.get("Authorization", ""))
        return Response(status_code=204)

    @app.get("/api/v1/sample-data")
    def sample_data():
        return Response(SAMPLE.read_bytes(), media_type="text/csv", headers={
            "Content-Disposition": 'attachment; filename="patients.csv"',
        })

    @app.post("/api/v1/migrations", status_code=201, response_model=MigrationJob)
    async def create(request: Request, identity: str = Depends(owner), sample: bool = True):
        throttle(request)
        if sample:
            payload = SAMPLE.read_bytes()
            filename = SAMPLE.name
        else:
            if not uploads:
                raise HTTPException(403, "This environment accepts the bundled synthetic CSV only")
            kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
            if kind not in {"text/csv", "application/octet-stream"}:
                raise HTTPException(415, "Send a CSV body")
            filename = request.query_params.get("filename", "")
            stem = filename[:-4]
            if (not filename.lower().endswith(".csv") or stem.startswith(".")
                    or not stem.strip() or not re.fullmatch(r"[\w .()-]{1,120}", stem)):
                raise HTTPException(422, "Provide a valid CSV filename")
            data = bytearray()
            async for chunk in request.stream():
                if len(data) + len(chunk) > settings.max_upload_size:
                    raise HTTPException(413, "CSV exceeds upload limit")
                data.extend(chunk)
            payload = bytes(data)
        try:
            return await run_in_threadpool(service.create, payload, filename, identity)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None

    @app.get("/api/v1/migrations", response_model=list[MigrationJob])
    def list_jobs(identity: str = Depends(owner)):
        return service.list(identity)

    @app.get("/api/v1/migrations/{job_id}", response_model=MigrationJob)
    def job(job_id: str, identity: str = Depends(owner)):
        with service.lock:
            return service.get(job_id, identity).job.model_copy(deep=True)

    @app.post("/api/v1/migrations/{job_id}/run", status_code=202, response_model=MigrationJob)
    def run(
        job_id: str, options: RunOptions, tasks: BackgroundTasks, identity: str = Depends(owner),
    ):
        if options.max_retries is not None and options.max_retries > settings.max_retries:
            raise HTTPException(422, "Retry count exceeds server limit")
        if options.scenario not in DEMO_SCENARIOS or (not demo and options.scenario != "success"):
            raise HTTPException(422, "Scenario is unavailable")
        if options.scenario == "partial" and not options.dry_run:
            patients = prepared(job_id, identity).summary.normalized
            if (options.batch_size or settings.batch_size) >= patients:
                raise HTTPException(422, "Partial success requires at least two batches")
        if not options.dry_run and not settings.shc_api_token.get_secret_value():
            raise HTTPException(503, "API credentials are missing")
        override = options.model_dump(include={"batch_size", "max_retries"}, exclude_none=True)
        config = settings.model_copy(update=override)
        entry = service.start(job_id, identity, dry_run=options.dry_run)
        tasks.add_task(
            service.run, entry, config, client_context, options.dry_run,
            options.scenario if demo else None,
        )
        return entry.job.model_copy(deep=True)

    def prepared(job_id, identity):
        with service.lock:
            migration = service.get(job_id, identity).migration
            if migration is None:
                raise HTTPException(409, "Validation is still in progress")
            return migration

    @app.get("/api/v1/migrations/{job_id}/records")
    def records(job_id: str, identity: str = Depends(owner)):
        migration = prepared(job_id, identity)
        return {
            "raw": migration.raw, "normalized": migration.patients,
            "duplicates": migration.duplicates,
        }

    @app.get("/api/v1/migrations/{job_id}/anomalies", response_model=list[DataAnomaly])
    def anomalies(job_id: str, identity: str = Depends(owner)):
        return prepared(job_id, identity).anomalies

    def completed(job_id, identity):
        with service.lock:
            entry = service.get(job_id, identity)
            if entry.job.summary.status not in {
                Status.COMPLETED, Status.PARTIALLY_COMPLETED, Status.FAILED,
            }:
                raise HTTPException(409, "Results are available after execution")
            return entry.migration

    @app.get("/api/v1/migrations/{job_id}/batches", response_model=list[BatchResult])
    def batches(job_id: str, identity: str = Depends(owner)):
        return completed(job_id, identity).batches

    @app.get("/api/v1/migrations/{job_id}/report")
    def report(job_id: str, identity: str = Depends(owner)):
        migration = completed(job_id, identity)
        return artifacts(migration)["migration_report.json"] | {
            "failures": migration.failures,
        }

    @app.get("/api/v1/migrations/{job_id}/download/{artifact}")
    def download(job_id: str, artifact: str, identity: str = Depends(owner)):
        if artifact != NORMALIZED_CSV and artifact not in ARTIFACTS:
            raise HTTPException(404, "Unknown artifact")
        headers = {
            "Content-Disposition": f'attachment; filename="{artifact}"',
            "Cache-Control": "no-store",
        }
        if artifact == NORMALIZED_CSV:
            migration = prepared(job_id, identity)
            if not migration.patients:
                raise HTTPException(409, "There are no valid patient records to export")
            return Response(normalized_csv(migration), media_type="text/csv", headers=headers)
        return JSONResponse(artifacts(completed(job_id, identity))[artifact], headers=headers)

    return app


app = create_app()
