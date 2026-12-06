import csv
import io

import pytest

from app.config import SAMPLE, Settings
from app.etl.extractor import HEADERS, extract
from app.etl.normalizer import balance, timestamp
from app.etl.pipeline import prepare


def document(*rows):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(HEADERS)
    writer.writerows(rows)
    return stream.getvalue().encode()


def patient(pid="P-1", dob="1988-07-04", modified="2026-10-01T10:00:00Z", amount="1"):
    return (pid, "First", "Last", dob, " ", "", amount, modified)


def test_exact_sample():
    migration = prepare(SAMPLE.read_bytes(), Settings())
    summary = migration.summary
    assert (summary.raw, summary.normalized, summary.duplicates, summary.validation_failures) == (
        9, 7, 2, 0,
    )
    assert [p.account_balance for p in migration.patients] == [
        0, 1250, 300, 2450.75, 0, 45.5, -15,
    ]
    assert [str(p.dob) for p in migration.patients] == [
        "1980-05-15", "1992-12-31", "1975-04-25", "1960-11-02",
        "1988-07-04", "1985-08-20", "1999-08-15",
    ]
    assert migration.patients[0].email == "john.doe@newemail.com"
    assert migration.patients[1].email is migration.patients[1].phone is None
    repairs = [x for x in migration.anomalies if x.category == "malformed_csv_recovery"]
    assert len(repairs) == 1 and repairs[0].row == 3
    assert migration.duplicates[1].retained_row == 4


@pytest.mark.parametrize("payload", [b"", b"name,dob\n", b"\xff"])
def test_invalid_input(payload):
    with pytest.raises(ValueError):
        extract(payload, 1000, 10)


def test_bom_quotes_and_limits():
    payload = b"\xef\xbb\xbf" + document(patient(amount="2,450.75"))
    extraction = extract(payload, 1000, 1)
    assert extraction.rows[0].fields["account_balance"] == "2,450.75"
    assert not extraction.anomalies
    with pytest.raises(ValueError, match="byte limit"):
        extract(payload, 1, 1)
    with pytest.raises(ValueError, match="record limit"):
        extract(document(patient(), patient()), 1000, 1)


def test_bad_width_and_syntax():
    header = ",".join(HEADERS).encode()
    malformed = header + b"\nP-1,First,Last,1988-07-04,,,12,34,2026-01-01T00:00:00Z\n"
    result = extract(malformed, 1000, 10)
    assert len(result.failures) == 1
    with pytest.raises(ValueError, match="syntax"):
        extract(header + b'\n"unterminated', 1000, 10)


@pytest.mark.parametrize(
    ("raw", "expected"), [("$150.50", 150.5), ("€300.00", 300), ("$-15.00", -15), ("0.00", 0)],
)
def test_amounts(raw, expected):
    assert balance(raw) == expected


@pytest.mark.parametrize("raw", ["1,2", "NaN", "Infinity", "1.2.3", "9" * 400])
def test_invalid_amount(raw):
    with pytest.raises(ValueError):
        balance(raw)


def test_timestamp_and_tie():
    assert timestamp("2026-10-01T12:00:00+02:00") == timestamp("2026-10-01T10:00:00Z")
    data = document(
        patient(amount="3", modified="2026-10-01T12:00:00+02:00"),
        patient(amount="1", modified="2025-01-01T00:00:00Z"),
        patient(amount="2", dob="07/04/1988"),
    )
    migration = prepare(data, Settings())
    assert migration.patients[0].account_balance == 2
    assert migration.patients[0].dob.isoformat() == "1988-07-04"
    assert "tie" in migration.duplicates[0].reason


@pytest.mark.parametrize("suffix", ["+02:60", "+24:00", ""])
def test_timestamp_rejects_invalid_offsets(suffix):
    with pytest.raises(ValueError, match="timezone-aware"):
        timestamp(f"2026-10-01T12:00:00{suffix}")


def test_invalid_latest_blocks_older_patient():
    data = document(patient(dob="02/30/2000"), patient(modified="2026-01-01T00:00:00Z"))
    migration = prepare(data, Settings())
    assert not migration.patients and migration.summary.validation_failures == 2
    assert any(a.category == "invalid_latest_conflict" for a in migration.anomalies)
    assert [a.row for a in migration.anomalies if a.category == "invalid_record"] == [2, 3]
