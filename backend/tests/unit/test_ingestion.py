import json

import httpx
import pytest

from app.config import Settings
from app.etl.pipeline import execute, prepare
from app.integrations.rate_limiter import RateLimiter
from app.integrations.retry_policy import retry_delay
from app.integrations.shc_client import SHCClient, acknowledges_batch
from unit.test_etl import document, patient


class Clock:
    now = 0.0

    def read(self):
        return self.now

    def wait(self, seconds):
        self.now += seconds


def migrate(statuses, count=9, batch_size=2, retry_after="1"):
    captured = []
    clock = Clock()
    settings = Settings(
        shc_api_token="test", batch_size=batch_size, retry_base_delay=0.01,
    )

    def handle(request):
        assert request.method == "POST"
        assert request.headers["Authorization"] == "Bearer test"
        ids = [item["patient_id"] for item in json.loads(request.content)["patients"]]
        captured.append((ids, clock.read(), request.headers["Idempotency-Key"]))
        status = next(statuses, 201)
        if status is None:
            raise httpx.ReadTimeout("timed out", request=request)
        if status == "connect":
            raise httpx.ConnectError("connection failed", request=request)
        if status == "short_ack":
            return httpx.Response(200, json={"accepted": 1})
        return httpx.Response(status, headers={"Retry-After": retry_after} if status == 429 else {})

    migration = prepare(document(*(patient(str(i)) for i in range(count))), settings)
    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        client = SHCClient(
            settings, RateLimiter(5, clock.read, clock.wait), http, wait=clock.wait,
        )
        execute(migration, settings, client)
    return migration, captured


@pytest.mark.parametrize("retry", [False, True])
def test_batches_and_rolling_rate(retry):
    result, calls = migrate(iter([503, 503] if retry else []), count=601, batch_size=100)
    delivered = calls[2:] if retry else calls
    assert [len(ids) for ids, _, _ in delivered] == [100] * 6 + [1]
    assert all(len(ids) <= 100 for ids, _, _ in calls)
    assert [patient_id for ids, _, _ in delivered for patient_id in ids] == sorted(
        str(i) for i in range(601)
    )
    times = [time for _, time, _ in calls]
    assert all(later >= earlier + 1 for earlier, later in zip(times, times[5:]))
    assert result.summary.batches == 7
    assert result.summary.submitted == result.summary.accepted == 601
    assert result.summary.retries == (2 if retry else 0)
    if retry:
        assert calls[0][0] == calls[1][0] == calls[2][0]
        assert calls[0][2] == calls[1][2] == calls[2][2]


def test_retry_after_and_stable_ids():
    result, calls = migrate(iter([429, 201]))
    assert calls[1][1] == 1
    assert calls[0][2] == calls[1][2]
    assert result.summary.accepted == 9


def test_fractional_clock_does_not_wait_at_an_expired_deadline():
    clock = Clock()
    clock.now = 0.13
    limiter = RateLimiter(1, clock.read, clock.wait)
    limiter.acquire()
    limiter.acquire()
    assert clock.now == 1.13


@pytest.mark.parametrize("code", [401, 403])
def test_auth_stops_later_batches(code):
    result, calls = migrate(iter([code]))
    assert len(calls) == 1
    assert result.summary.rejected == 2
    assert result.summary.skipped == 7


def test_400_continues_and_exhaustion_is_uncertain():
    result, _ = migrate(iter([400, 503, None, "connect", 401]), count=10)
    assert result.summary.accepted == 0
    assert (result.summary.rejected, result.summary.uncertain, result.summary.skipped) == (4, 2, 4)
    assert result.summary.submitted == 6 and result.summary.retries == 2
    assert result.batches[1].events == [503, None, None]
    assert all(item.row == int(item.patient_id) + 2 for item in result.failures)


def test_partial_rejection_continues_and_exhaustion_is_uncertain():
    result, _ = migrate(iter([400, 503, None, 503]))
    assert result.summary.accepted == 5
    assert result.summary.rejected == result.summary.uncertain == 2
    assert result.summary.retries == 2
    assert result.failures[0].status_code == 400
    assert result.summary.status == "PARTIALLY_COMPLETED"


def test_conflicting_acknowledgment_is_uncertain_without_replaying():
    result, calls = migrate(iter(["short_ack"]), count=2)
    assert len(calls) == 1
    assert result.summary.accepted == 0 and result.summary.uncertain == 2
    assert all(item.status_code == 200 for item in result.failures)


def test_invalid_declared_json_is_not_an_acknowledgment():
    assert not acknowledges_batch(
        httpx.Response(200, headers={"Content-Type": "application/json"}, content=b"{"),
        2,
    )
    assert not acknowledges_batch(httpx.Response(200, json=[]), 2)
    assert acknowledges_batch(httpx.Response(204), 2)


def test_retry_after_uses_backoff_floor_and_respects_ceiling():
    def delay(attempt, header):
        return retry_delay(attempt, header, 0.25, 2, jitter=lambda _minimum, maximum: maximum)

    assert [delay(i, "0") for i in range(5)] == [0.25, 0.5, 1, 2, 2]
    assert delay(0, "1") == 1
    assert delay(1, "invalid") == 0.5
    assert delay(1, "Sun, 06 Nov 1994 08:49:37 GMT") == 0.5
    result, calls = migrate(iter([429]), count=2, retry_after="10")
    assert len(calls) == 1
    assert result.summary.rejected == 2 and result.summary.retries == 0
