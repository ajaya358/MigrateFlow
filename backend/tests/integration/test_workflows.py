import json

import pytest
from fastapi.testclient import TestClient

from app.cli import main
from app.config import SAMPLE, Settings
from app.etl.pipeline import prepare
from app.main import create_app
from mock_shc.main import create_mock


def test_cli_dry_run(tmp_path):
    assert main(["--dry-run", "--input", str(SAMPLE), "--output", str(tmp_path)]) == 0
    assert json.loads((tmp_path / "failed_records.json").read_bytes()) == []
    assert len(json.loads((tmp_path / "normalized_records.json").read_bytes())) == 7
    report = json.loads((tmp_path / "migration_report.json").read_bytes())
    assert report["summary"]["dry_run"] and report["summary"]["submitted"] == 0


def test_cli_configuration_error_exits_without_submitting(tmp_path, monkeypatch):
    monkeypatch.setenv("SHC_API_TOKEN", "")
    assert main(["--input", str(SAMPLE), "--output", str(tmp_path)]) == 1
    assert not list(tmp_path.iterdir())


def test_mock_auth_idempotency_and_size():
    data = prepare(SAMPLE.read_bytes(), Settings())
    payload = {"patients": [p.model_dump(mode="json") for p in data.patients]}
    headers = {"Authorization": "Bearer local", "Idempotency-Key": "test"}
    with TestClient(create_mock("local")) as client:
        assert client.post("/v1/patients", json=payload).status_code == 401
        assert client.post("/v1/patients", json=payload, headers=headers).json()["accepted"] == 7
        assert client.post("/v1/patients", json=payload, headers=headers).json()["replayed"]
        assert client.post(
            "/v1/patients", json={"patients": payload["patients"] * 20}, headers=headers,
        ).status_code == 422
        assert client.post(
            "/v1/patients", json={"patients": payload["patients"][:1]}, headers=headers,
        ).status_code == 409


@pytest.mark.parametrize(
    ("scenario", "status", "accepted", "rejected", "uncertain", "retries"),
    [
        ("success", "COMPLETED", 7, 0, 0, 0),
        ("unavailable", "COMPLETED", 7, 0, 0, 1),
        ("rate_limit", "COMPLETED", 7, 0, 0, 1),
        ("rejection", "FAILED", 0, 7, 0, 0),
        ("exhaustion", "FAILED", 0, 0, 7, 2),
    ],
)
def test_console_lifecycle(scenario, status, accepted, rejected, uncertain, retries):
    with TestClient(create_app(Settings(app_env="production"))) as api:
        session = {"X-Migration-Session": api.post("/api/v1/session").json()["token"]}
        other = {"X-Migration-Session": api.post("/api/v1/session").json()["token"]}
        base = "/api/v1/migrations"
        assert api.post(f"{base}?sample=false", headers=session).status_code == 403
        response = api.post(base, headers=session)
        assert response.status_code == 201
        assert response.json()["summary"]["status"] == "READY"
        resource = f"{base}/{response.json()['id']}"
        assert api.get(resource, headers=other).status_code == 404
        assert api.get(f"{resource}/report", headers=session).status_code == 409
        started = api.post(f"{resource}/run", json={"scenario": scenario}, headers=session)
        assert started.status_code == 202
        summary = api.get(resource, headers=session).json()["summary"]
        assert (summary["status"], summary["accepted"], summary["rejected"],
                summary["uncertain"], summary["retries"]) == (
            status, accepted, rejected, uncertain, retries,
        )
        assert api.post(f"{resource}/run", json={}, headers=session).status_code == 409
        path = f"{resource}/download/failed_records.json"
        assert api.get(path, headers=other).status_code == 404
        assert len(api.get(path, headers=session).json()) == rejected + uncertain


def test_local_upload():
    with TestClient(create_app(Settings(demo_mode=False, max_upload_size=1000))) as api:
        session = {"X-Migration-Session": api.post("/api/v1/session").json()["token"],
                   "Content-Type": "text/csv"}
        target = "/api/v1/migrations?sample=false&filename=patients.csv"
        assert api.post(target, content=b"X" * 1001, headers=session).status_code == 413
        assert api.post(
            target.replace("patients.csv", "patients.xlsx"), content=b"x", headers=session,
        ).status_code == 422
        assert api.post(target, content=SAMPLE.read_bytes(), headers=session).status_code == 201


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (b"", "CSV is empty"),
        (b"patient_id,dob\n", "Missing required CSV columns"),
        (SAMPLE.read_bytes().splitlines()[0] + b"\n", "no patient records"),
    ],
)
def test_local_upload_schema_errors(body, message):
    with TestClient(create_app(Settings(allow_custom_uploads=True))) as api:
        session = {"X-Migration-Session": api.post("/api/v1/session").json()["token"],
                   "Content-Type": "text/csv"}
        target = "/api/v1/migrations?sample=false&filename=input.csv"
        response = api.post(target, content=body, headers=session)
        assert response.status_code == 422
        assert message in response.json()["detail"]


def test_production_cannot_enable_custom_uploads():
    settings = Settings(app_env="production", allow_custom_uploads=True)
    with TestClient(create_app(settings)) as api:
        session = {"X-Migration-Session": api.post("/api/v1/session").json()["token"],
                   "Content-Type": "text/csv"}
        assert api.get("/api/v1/config").json()["uploads"] is False
        assert api.get("/api/v1/sample-data").content == SAMPLE.read_bytes()
        target = "/api/v1/migrations?sample=false&filename=custom.csv"
        assert api.post(target, content=SAMPLE.read_bytes(), headers=session).status_code == 403


def test_validation_error_does_not_echo_input():
    with TestClient(create_app(Settings())) as api:
        session = {"X-Migration-Session": api.post("/api/v1/session").json()["token"]}
        job = api.post("/api/v1/migrations", headers=session).json()
        response = api.post(
            f"/api/v1/migrations/{job['id']}/run", json={"batch_size": "sensitive"},
            headers=session,
        )
        assert response.status_code == 422
        assert "sensitive" not in response.text


def test_partial_migration_report_and_private_cache():
    with TestClient(create_app(Settings())) as api:
        session = api.post("/api/v1/session")
        assert session.headers["Cache-Control"] == "no-store"
        headers = {"X-Migration-Session": session.json()["token"]}
        job = api.post("/api/v1/migrations", headers=headers).json()
        resource = f"/api/v1/migrations/{job['id']}"
        assert api.post(
            f"{resource}/run", json={"scenario": "partial"}, headers=headers,
        ).status_code == 422
        assert api.post(
            f"{resource}/run", json={"scenario": "partial", "batch_size": 4}, headers=headers,
        ).status_code == 202
        report = api.get(f"{resource}/report", headers=headers)
        assert report.headers["Cache-Control"] == "no-store"
        assert report.json()["summary"]["status"] == "PARTIALLY_COMPLETED"
        assert report.json()["summary"]["accepted"] == 3
        assert [batch["events"] for batch in report.json()["batches"]] == [[400], [200]]
        failed = api.get(f"{resource}/download/failed_records.json", headers=headers).json()
        assert len(failed) == 4 and all(item["status_code"] == 400 for item in failed)
