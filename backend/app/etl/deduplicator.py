from collections import defaultdict
from datetime import datetime

from app.models import (
    DataAnomaly,
    DuplicateResolution,
    FailedRecord,
    NormalizedPatientRecord,
)

Candidate = tuple[datetime, int, NormalizedPatientRecord | None]


def resolve(candidates: list[tuple[str, Candidate]]):
    groups = defaultdict(list)
    for patient_id, candidate in candidates:
        groups[patient_id].append(candidate)
    patients = []
    source_rows = {}
    decisions = []
    conflicts = []
    failures = []
    for patient_id, group in sorted(groups.items()):
        latest_time, latest_row, patient = max(group, key=lambda item: item[:2])
        if patient is not None:
            patients.append(patient)
            source_rows[patient_id] = latest_row
        for modified, row, record in group:
            if row == latest_row or record is None:
                continue
            if patient is None:
                reason = "Older version withheld because the winning version failed validation"
                conflicts.append(DataAnomaly(
                    row=latest_row, category="invalid_latest_conflict", reason=reason,
                ))
                failures.append(FailedRecord(
                    row=row, patient_id=patient_id, outcome="validation", reason=reason,
                ))
                continue
            decisions.append(DuplicateResolution(
                patient_id=patient_id, retained_row=latest_row, discarded_row=row,
                retained_timestamp=latest_time, discarded_timestamp=modified,
                reason="Later source row breaks timestamp tie"
                if modified == latest_time else "More recent UTC timestamp",
            ))
    return patients, source_rows, decisions, conflicts, failures
