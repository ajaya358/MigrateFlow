import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from app.cli import main
from app.config import SAMPLE, Settings
from app.etl.pipeline import prepare
from app.main import create_app
from mock_shc.main import create_mock

TEST_PASSWORD = "synthetic reviewer test password"
TEST_SALT = bytes(16)
TEST_HASH = "pbkdf2_sha256$" + TEST_SALT.hex() + "$" + hashlib.pbkdf2_hmac(
    "sha256", TEST_PASSWORD.encode(), TEST_SALT, 600_000,
).hex()


def reviewer_session(api):
    result = api.post(
        "/api/v1/auth/login", json={"username": "reviewer", "password": TEST_PASSWORD},
    )
    assert result.status_code == 200
    return {"Authorization": f"Bearer {result.json()['token']}"}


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
    settings = Settings(app_env="production", reviewer_password_hash=TEST_HASH)
    with TestClient(create_app(settings)) as api:
        session = reviewer_session(api)
        other = reviewer_session(api)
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
    settings = Settings(
        app_env="production", allow_custom_uploads=True, reviewer_password_hash=TEST_HASH,
    )
    with TestClient(create_app(settings)) as api:
        session = reviewer_session(api) | {"Content-Type": "text/csv"}
        assert api.get("/api/v1/config", headers=session).json()["uploads"] is False
        assert api.get("/api/v1/sample-data", headers=session).content == SAMPLE.read_bytes()
        target = "/api/v1/migrations?sample=false&filename=custom.csv"
        assert api.post(target, content=SAMPLE.read_bytes(), headers=session).status_code == 403


def test_missing_hash_fails_closed_and_health_remains_public():
    with TestClient(create_app(Settings(app_env="production"))) as api:
        assert api.get("/health").json() == {"status": "ok"}
        response = api.get("/api/v1/sample-data")
        assert response.status_code == 401
        assert response.headers["Cache-Control"] == "no-store"
        assert api.post(
            "/api/v1/auth/login", json={"username": "reviewer", "password": "test"},
        ).status_code == 503


def test_reviewer_logout_and_expiry(monkeypatch):
    import app.services.reviewer_auth as reviewer_auth

    with TestClient(create_app(Settings(reviewer_auth_enabled=True,
                                        reviewer_password_hash=TEST_HASH))) as api:
        session = reviewer_session(api)
        assert api.get("/api/v1/auth/status", headers=session).json() == {"username": "reviewer"}
        assert api.post("/api/v1/auth/logout", headers=session).status_code == 204
        assert api.get("/api/v1/config", headers=session).status_code == 401
        session = reviewer_session(api)
        later = reviewer_auth.monotonic() + reviewer_auth.SESSION_SECONDS + 1
        monkeypatch.setattr(reviewer_auth, "monotonic", lambda: later)
        assert api.get("/api/v1/config", headers=session).status_code == 401


def test_invalid_reviewer_credentials_share_error_and_are_throttled():
    with TestClient(create_app(Settings(reviewer_auth_enabled=True,
                                        reviewer_password_hash=TEST_HASH))) as api:
        login = "/api/v1/auth/login"
        wrong_user = api.post(login, json={"username": "other", "password": TEST_PASSWORD})
        assert wrong_user.status_code == 401
        for _ in range(11):
            wrong_password = api.post(login, json={"username": "reviewer", "password": "incorrect"})
            assert wrong_password.status_code == 401
            assert wrong_password.json() == wrong_user.json()
        assert api.post(
            login, json={"username": "reviewer", "password": TEST_PASSWORD},
        ).status_code == 429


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
