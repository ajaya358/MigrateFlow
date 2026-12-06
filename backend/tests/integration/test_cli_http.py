import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from threading import Thread

import pytest
import uvicorn

from app.config import SAMPLE, Settings
from mock_shc.main import create_mock


@pytest.mark.parametrize(
    ("scenario", "exit_code", "events", "accepted", "rejected", "uncertain"),
    [
        ("success", 0, [[200], [200], [200]], 7, 0, 0),
        ("rejection", 2, [[400], [400], [400]], 0, 7, 0),
        ("rate_limit", 0, [[429, 200]], 7, 0, 0),
        ("unavailable", 0, [[503, 200]], 7, 0, 0),
        ("timeout", 2, [[None, None, None]], 0, 0, 7),
    ],
)
def test_cli_over_real_loopback(
    tmp_path, scenario, exit_code, events, accepted, rejected, uncertain,
):
    mock = create_mock("loopback-test-token")
    requests = []

    async def app(scope, receive, send):
        if scope["type"] == "http":
            requests.append((scope["method"], scope["path"], scope["query_string"]))
            if scenario == "timeout":
                await asyncio.sleep(0.25)
            else:
                scope = dict(scope, headers=[
                    *scope["headers"], (b"x-mock-scenario", scenario.encode()),
                ])
        await mock(scope, receive, send)

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="error"))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.01)
            assert server.started
            env = {
                name: value for name, value in os.environ.items()
                if name.upper() not in {key.upper() for key in Settings.model_fields}
            }
            env.update(
                CSV_PATH=str(SAMPLE), OUTPUT_DIR=str(tmp_path),
                SHC_API_URL=f"http://127.0.0.1:{port}/v1/patients?target=loopback",
                SHC_API_TOKEN="loopback-test-token", MAX_RETRIES="2",
                BATCH_SIZE="3" if len(events) == 3 else "100",
                REQUEST_TIMEOUT="0.08" if scenario == "timeout" else "2",
                RETRY_BASE_DELAY="0.02",
            )
            command = subprocess.run(
                [sys.executable, "-m", "app.cli"],
                cwd=Path(__file__).resolve().parents[2],
                env=env, capture_output=True, text=True, timeout=15,
            )
            assert command.returncode == exit_code, command.stderr
            assert "loopback-test-token" not in command.stderr
        finally:
            server.should_exit = True
            thread.join(5)

    report = json.loads((tmp_path / "migration_report.json").read_bytes())
    summary = report["summary"]
    assert (summary["accepted"], summary["rejected"], summary["uncertain"]) == (
        accepted, rejected, uncertain,
    )
    assert summary["normalized"] == 7 and summary["submitted"] == 7
    assert [batch["events"] for batch in report["batches"]] == events
    assert requests == [("POST", "/v1/patients", b"target=loopback")] * sum(map(len, events))
    normalized = json.loads((tmp_path / "normalized_records.json").read_bytes())
    assert len(normalized) == 7
    failures = json.loads((tmp_path / "failed_records.json").read_bytes())
    assert len(failures) == rejected + uncertain
    assert all(row["patient_id"] and row["batch_id"] and row["row"] for row in failures)
