import csv
import io
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.config import SAMPLE, Settings
from app.main import create_app

COLUMNS = [
    "patient_id", "first_name", "last_name", "dob", "email", "phone",
    "account_balance", "last_modified",
]


@pytest.fixture
def local_api():
    with TestClient(create_app(Settings(allow_custom_uploads=True))) as api:
        headers = {"X-Migration-Session": api.post("/api/v1/session").json()["token"]}
        yield api, headers


def upload(api, headers, filename, content):
    return api.post(
        "/api/v1/migrations", params={"sample": "false", "filename": filename},
        headers={**headers, "Content-Type": "text/csv"}, content=content,
    )


@pytest.mark.parametrize("filename", [
    "patients.csv", "patients (1).csv", "patients (2).csv", "Patient Records.csv",
    "patient-data.csv", "patient_data_2026.csv", "patients.CSV",
])
def test_csv_browser_filenames(local_api, filename):
    api, headers = local_api
    result = upload(api, headers, filename, SAMPLE.read_bytes())
    assert result.status_code == 201
    assert result.json()["filename"] == filename


@pytest.mark.parametrize("filename", [
    "../patients.csv", r"..\patients.csv", "folder/patients.csv", r"C:\patients.csv",
    "patients\x00.csv", "patients\n.csv", "patients\t.csv", "patients\x7f.csv",
    "patients.xlsx", "patients.csv.exe", "x" * 121 + ".csv",
])
def test_unsafe_csv_filenames(local_api, filename):
    api, headers = local_api
    assert upload(api, headers, filename, SAMPLE.read_bytes()).status_code == 422


def test_sample_exports_without_ingestion(local_api):
    api, headers = local_api
    assert api.get("/api/v1/sample-data").content == SAMPLE.read_bytes()
    uploaded = upload(api, headers, "patients (1).csv", SAMPLE.read_bytes()).json()
    summary = uploaded["summary"]
    assert [summary[key] for key in (
        "raw", "normalized", "duplicates", "validation_failures", "submitted", "accepted",
    )] == [9, 7, 2, 0, 0, 0]
    path = f"/api/v1/migrations/{uploaded['id']}"
    anomalies = api.get(f"{path}/anomalies", headers=headers).json()
    assert sum(row["category"] == "malformed_csv_recovery" for row in anomalies) == 1
    export = f"{path}/download/normalized_patients.csv"
    response = api.get(export, headers=headers)
    assert response.status_code == 200
    assert response.headers["Content-Type"] == "text/csv; charset=utf-8"
    assert response.headers["Content-Disposition"] == (
        'attachment; filename="normalized_patients.csv"'
    )
    assert response.headers["Cache-Control"] == "no-store"
    assert api.get(export).status_code == 401
    other = {"X-Migration-Session": api.post("/api/v1/session").json()["token"]}
    assert api.get(export, headers=other).status_code == 404
    assert api.get(f"{path}/download/migration_report.json", headers=headers).status_code == 409
    assert api.get(path, headers=headers).json()["summary"]["status"] == "READY"

    parsed = list(csv.reader(io.StringIO(response.text, newline="")))
    assert parsed[0] == COLUMNS
    assert len(parsed[1:]) == 7 and all(len(row) == 8 for row in parsed)
    rows = {row[0]: dict(zip(COLUMNS, row, strict=True)) for row in parsed[1:]}
    assert len(rows) == 7
    assert rows["P-1001"]["email"] == "john.doe@newemail.com"
    assert rows["P-1001"]["account_balance"] == "0.00"
    assert rows["P-1002"]["dob"] == "1992-12-31"
    assert rows["P-1002"]["account_balance"] == "1250.00"
    assert rows["P-1002"]["last_modified"] == "2026-10-02T11:30:00Z"
    assert rows["P-1002"]["email"] == rows["P-1002"]["phone"] == ""
    assert rows["P-1003"]["dob"] == "1975-04-25"
    assert rows["P-1003"]["last_modified"] == "2026-10-03T09:15:00Z"
    assert Decimal(rows["P-1004"]["account_balance"]) == Decimal("2450.75")
    assert rows["P-1007"]["account_balance"] == "-15.00"


def test_custom_export_quotes_and_neutralizes_formula_text(local_api):
    api, headers = local_api
    content = io.StringIO(newline="")
    data = [
        ["CUSTOM-1", "=1+1", 'Néw, "Name"\nLine', "01/02/1990", "@mail", "+123", "-1.234",
         "2026-10-01T00:00:00Z"],
        ["CUSTOM-1", "Older", "Name", "1990-01-02", "", "", "10", "2026-09-01T00:00:00Z"],
        ["CUSTOM-2", "＝1+1", "-Name", "1990-01-02", "\ufeff=1", "", "20",
         "2026-10-01T00:00:00Z"],
    ]
    writer = csv.writer(content)
    writer.writerow(COLUMNS)
    writer.writerows(data)
    job = upload(api, headers, "custom.csv", content.getvalue().encode()).json()
    assert job["summary"]["normalized"] == 2
    assert job["summary"]["duplicates"] == 1
    path = f"/api/v1/migrations/{job['id']}"
    response = api.get(f"{path}/download/normalized_patients.csv", headers=headers)
    rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8"), newline="")))
    assert len(rows) == 2
    assert rows[0] == {
        "patient_id": "CUSTOM-1", "first_name": "'=1+1", "last_name": 'Néw, "Name"\nLine',
        "dob": "1990-01-02", "email": "'@mail", "phone": "'+123", "account_balance": "-1.234",
        "last_modified": "2026-10-01T00:00:00Z",
    }
    assert rows[1]["first_name"] == "'＝1+1"
    assert rows[1]["last_name"] == "'-Name"
    assert rows[1]["email"] == "'\ufeff=1"
    assert rows[1]["phone"] == ""
    assert api.post(f"{path}/run", headers=headers, json={"dry_run": True}).status_code == 202
    normalized = api.get(f"{path}/download/normalized_records.json", headers=headers).json()
    assert normalized[0]["first_name"] == "=1+1"
    assert normalized[0]["phone"] == "+123"


def test_export_requires_a_valid_record(local_api):
    api, headers = local_api
    sample_header = SAMPLE.read_bytes().splitlines()[0]
    job = upload(api, headers, "invalid.csv", sample_header + b"\ninvalid\n").json()
    path = f"/api/v1/migrations/{job['id']}/download/normalized_patients.csv"
    assert api.get(path, headers=headers).status_code == 409
