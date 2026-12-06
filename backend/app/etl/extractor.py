import csv
import io
from dataclasses import dataclass, field
from datetime import datetime

from app.models import DataAnomaly, FailedRecord, RawPatientRecord

from .normalizer import balance, timestamp

HEADERS = (
    "patient_id", "first_name", "last_name", "dob", "email", "phone",
    "account_balance", "last_modified",
)


@dataclass
class Extraction:
    raw_count: int = 0
    rows: list[RawPatientRecord] = field(default_factory=list)
    failures: list[FailedRecord] = field(default_factory=list)
    anomalies: list[DataAnomaly] = field(default_factory=list)
    invalid_candidates: list[tuple[str, datetime, int]] = field(default_factory=list)


def extract(payload: bytes, max_size: int, max_records: int) -> Extraction:
    if len(payload) > max_size:
        raise ValueError("Input exceeds byte limit")
    try:
        stream = io.StringIO(payload.decode("utf-8-sig"), newline="")
    except UnicodeDecodeError:
        raise ValueError("Input must use UTF-8 encoding") from None
    reader = csv.reader(stream, strict=True)
    result = Extraction()
    try:
        header = next((row for row in reader if row and any(value.strip() for value in row)), [])
        if not header:
            raise ValueError("CSV is empty. Include a header and at least one patient record.")
        missing = [column for column in HEADERS if column not in header]
        if missing:
            raise ValueError(f"Missing required CSV columns: {', '.join(missing)}")
        if len(header) != len(HEADERS) or set(header) != set(HEADERS):
            raise ValueError("CSV must contain each required column once, without extra columns")
        while True:
            source_row = reader.line_num + 1
            row = next(reader, None)
            if row is None:
                break
            if not row or (len(row) == 1 and not row[0].strip()):
                continue
            result.raw_count += 1
            if result.raw_count > max_records:
                raise ValueError("Input exceeds record limit")
            if len(row) > len(header) and tuple(header) == HEADERS:
                amount = ",".join(row[6:-1])
                try:
                    balance(amount)
                    timestamp(row[-1])
                except ValueError:
                    try:
                        modified = timestamp(row[-1])
                    except ValueError:
                        pass
                    else:
                        if row[0].strip():
                            result.invalid_candidates.append(
                                (row[0].strip(), modified, source_row),
                            )
                else:
                    row = [*row[:6], amount, row[-1]]
                    result.anomalies.append(DataAnomaly(
                        row=source_row, category="malformed_csv_recovery",
                        reason="Recovered an unquoted grouped balance",
                        before=amount, after=f"{balance(amount):.2f}",
                    ))
            if len(row) != len(header):
                result.failures.append(FailedRecord(
                    row=source_row, outcome="validation", reason="Unexpected CSV field count",
                ))
                continue
            result.rows.append(RawPatientRecord(row=source_row, fields=dict(zip(header, row))))
    except csv.Error:
        raise ValueError(f"Invalid CSV syntax near line {reader.line_num}") from None
    if not result.raw_count:
        raise ValueError("CSV contains headers but no patient records.")
    return result
