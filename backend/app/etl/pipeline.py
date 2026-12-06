import logging
from dataclasses import dataclass, field
from time import monotonic

from app.models import (
    BatchResult,
    DataAnomaly,
    DuplicateResolution,
    FailedRecord,
    MigrationSummary,
    NormalizedPatientRecord,
    RawPatientRecord,
    Status,
)

from .deduplicator import resolve
from .extractor import extract
from .normalizer import normalize, timestamp

logger = logging.getLogger(__name__)


@dataclass
class Migration:
    summary: MigrationSummary
    raw: list[RawPatientRecord]
    patients: list[NormalizedPatientRecord]
    anomalies: list[DataAnomaly]
    duplicates: list[DuplicateResolution]
    failures: list[FailedRecord]
    source_rows: dict[str, int]
    batches: list[BatchResult] = field(default_factory=list)


def prepare(payload, settings):
    source = extract(payload, settings.max_upload_size, settings.max_records)
    candidates = [(pid, (ts, row, None)) for pid, ts, row in source.invalid_candidates]
    for raw in source.rows:
        pid = raw.fields["patient_id"].strip()
        try:
            normalized, changes = normalize(raw)
        except ValueError as error:
            source.failures.append(FailedRecord(
                row=raw.row, patient_id=pid or None, reason=str(error), outcome="validation",
            ))
            try:
                modified = timestamp(raw.fields["last_modified"])
            except ValueError:
                continue
            if pid:
                candidates.append((pid, (modified, raw.row, None)))
        else:
            source.anomalies.extend(changes)
            candidates.append((pid, (normalized.last_modified, raw.row, normalized)))

    patients, source_rows, decisions, conflicts, blocked = resolve(candidates)
    failures = source.failures + blocked
    anomalies = source.anomalies + conflicts + [
        DataAnomaly(row=item.row, category="invalid_record", reason=item.reason)
        for item in failures if item.row is not None
    ]
    summary = MigrationSummary(
        raw=source.raw_count, normalized=len(patients), duplicates=len(decisions),
        validation_failures=len(failures), status=Status.READY if patients else Status.FAILED,
    )
    return Migration(summary, source.rows, patients, anomalies, decisions, failures, source_rows)


def execute(migration, settings, client=None, *, scenario=None, progress=lambda *_: None):
    start = monotonic()
    counts = migration.summary
    counts.status = Status.RUNNING
    counts.dry_run = client is None
    authentication_failed = False
    if client:
        for index in range(0, len(migration.patients), settings.batch_size):
            batch_id = index // settings.batch_size + 1
            patients = migration.patients[index:index + settings.batch_size]
            if authentication_failed:
                counts.skipped += len(patients)
                migration.failures.extend(
                    FailedRecord(
                        batch_id=batch_id, patient_id=patient.patient_id, outcome="skipped",
                        row=migration.source_rows[patient.patient_id],
                        reason="Skipped after API authentication failure",
                    )
                    for patient in patients
                )
                continue
            if counts.duration_seconds >= 120 and scenario is not None:
                counts.skipped += len(migration.patients) - index
                migration.failures.extend(
                    FailedRecord(
                        batch_id=(index + offset) // settings.batch_size + 1,
                        patient_id=patient.patient_id, outcome="skipped",
                        row=migration.source_rows[patient.patient_id],
                        reason="Demo execution time limit",
                    )
                    for offset, patient in enumerate(migration.patients[index:])
                )
                break

            def on_event(code):
                counts.duration_seconds = round(monotonic() - start, 3)
                progress(batch_id, code)

            counts.submitted += len(patients)
            result = client.submit(batch_id, patients, scenario=scenario, event=on_event)
            migration.batches.append(result)
            counts.batches += 1
            counts.retries += len(result.events) - 1
            setattr(counts, result.outcome, getattr(counts, result.outcome) + len(patients))
            code = result.events[-1]
            authentication_failed = code in {401, 403}
            if result.outcome != "accepted":
                reason = {
                    "rejected": "API rejected the batch; individual results unavailable",
                    "uncertain": "Batch delivery could not be confirmed",
                }[result.outcome]
                migration.failures.extend(
                    FailedRecord(
                        batch_id=batch_id, patient_id=patient.patient_id, status_code=code,
                        row=migration.source_rows[patient.patient_id],
                        outcome=result.outcome, reason=reason,
                    )
                    for patient in patients
                )
            logger.info(
                "batch_finished",
                extra={"batch": batch_id, "http_status": code, "outcome": result.outcome},
            )
    success = counts.normalized if counts.dry_run else counts.accepted
    if not success:
        counts.status = Status.FAILED
    elif migration.failures:
        counts.status = Status.PARTIALLY_COMPLETED
    else:
        counts.status = Status.COMPLETED
    counts.duration_seconds = round(monotonic() - start, 3)
    return migration
