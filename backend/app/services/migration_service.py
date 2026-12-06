import hashlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from secrets import token_urlsafe
from threading import RLock
from time import monotonic
from uuid import uuid4

from fastapi import HTTPException

from app.etl.pipeline import Migration, execute, prepare
from app.models import MigrationJob, Status

logger = logging.getLogger(__name__)


@dataclass
class Entry:
    job: MigrationJob
    owner: str
    expires: float
    migration: Migration | None = None


class MigrationService:
    def __init__(self, settings):
        self.settings = settings
        self.entries: dict[str, Entry] = {}
        self.lock = RLock()

    def cleanup(self):
        now = monotonic()
        for key, entry in list(self.entries.items()):
            if entry.expires <= now and entry.job.summary.status not in {
                Status.CREATED, Status.VALIDATING, Status.RUNNING,
            }:
                del self.entries[key]

    def create(self, payload, filename, owner):
        with self.lock:
            self.cleanup()
            if len(self.entries) >= 24 or sum(e.owner == owner for e in self.entries.values()) >= 6:
                raise HTTPException(429, "Temporary job capacity reached. Try again after expiry.")
            job = MigrationJob(
                id=uuid4().hex, filename=filename, size=len(payload), created_at=datetime.now(UTC),
            )
            entry = Entry(job, owner, monotonic() + 1800)
            self.entries[job.id] = entry
            job.summary.status = Status.VALIDATING
        try:
            migration = prepare(payload, self.settings)
        except Exception:
            with self.lock:
                self.entries.pop(job.id, None)
            raise
        with self.lock:
            entry.migration = migration
            job.summary = migration.summary.model_copy()
        return job

    def get(self, job_id, owner):
        with self.lock:
            self.cleanup()
            entry = self.entries.get(job_id)
            if entry is None or entry.owner != owner:
                raise HTTPException(404, "Migration not found or expired")
            return entry

    def list(self, owner):
        with self.lock:
            self.cleanup()
            return [
                entry.job.model_copy(deep=True) for entry in reversed(self.entries.values())
                if entry.owner == owner and entry.migration is not None
            ]

    def start(self, job_id, owner, *, dry_run=False):
        with self.lock:
            entry = self.get(job_id, owner)
            if entry.job.summary.status != Status.READY:
                raise HTTPException(409, "Only a ready job can be started")
            entry.job.started_at = datetime.now(UTC)
            entry.job.summary.status = Status.RUNNING
            entry.job.summary.dry_run = dry_run
            return entry

    def run(self, entry, config, client_context, dry_run, scenario):
        job = entry.job
        migration = entry.migration
        if migration is None:
            return
        # Publish batch progress separately while the worker owns the mutable result.
        def progress(batch, code):
            with self.lock:
                if job.current_batch != batch:
                    job.current_events = []
                job.current_batch = batch
                job.current_events.append(code)
                job.summary = migration.summary.model_copy()
                job.summary.retries += len(job.current_events) - 1

        try:
            if dry_run:
                execute(migration, config)
            else:
                with client_context(config) as client:
                    execute(
                        migration, config, client,
                        scenario=f"{scenario}:{job.id}" if scenario is not None else None,
                        progress=progress,
                    )
        except Exception:
            logger.error("migration_worker_failed")
            migration.summary.status = Status.FAILED
        finally:
            with self.lock:
                job.summary = migration.summary.model_copy()
                job.ended_at = datetime.now(UTC)
                entry.expires = monotonic() + 1800


def owner_key(token):
    return hashlib.sha256(token.encode()).hexdigest()


def new_session():
    return token_urlsafe(32)
