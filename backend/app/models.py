from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, FiniteFloat


class Status(StrEnum):
    CREATED = "CREATED"
    VALIDATING = "VALIDATING"
    READY = "READY"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    FAILED = "FAILED"


class RawPatientRecord(BaseModel):
    row: int
    fields: dict[str, str]


class NormalizedPatientRecord(BaseModel):
    patient_id: str = Field(min_length=1)
    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    dob: date
    email: str | None
    phone: str | None
    account_balance: FiniteFloat
    last_modified: datetime


class DataAnomaly(BaseModel):
    row: int
    category: str
    reason: str
    before: str | None = None
    after: str | None = None


class DuplicateResolution(BaseModel):
    patient_id: str
    retained_row: int
    discarded_row: int
    retained_timestamp: datetime
    discarded_timestamp: datetime
    reason: str


class FailedRecord(BaseModel):
    row: int | None = None
    patient_id: str | None = None
    batch_id: int | None = None
    status_code: int | None = None
    outcome: str
    reason: str


class BatchResult(BaseModel):
    batch_id: int
    records: int
    events: list[int | None]
    outcome: str


class MigrationSummary(BaseModel):
    raw: int = 0
    normalized: int = 0
    duplicates: int = 0
    validation_failures: int = 0
    submitted: int = 0
    accepted: int = 0
    rejected: int = 0
    uncertain: int = 0
    skipped: int = 0
    batches: int = 0
    retries: int = 0
    duration_seconds: float = 0
    status: Status = Status.CREATED
    dry_run: bool = False


class MigrationJob(BaseModel):
    id: str
    filename: str
    size: int
    created_at: datetime
    started_at: datetime | None = None
    ended_at: datetime | None = None
    current_batch: int | None = None
    current_events: list[int | None] = Field(default_factory=list)
    summary: MigrationSummary = Field(default_factory=MigrationSummary)
