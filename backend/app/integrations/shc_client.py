import hashlib
import json
from time import sleep

import httpx

from app.models import BatchResult

from .retry_policy import retry_delay


def acknowledges_batch(response, size):
    if response.status_code == 204:
        return True
    media_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
    is_json = media_type == "application/json" or media_type.endswith("+json")
    try:
        body = response.json()
    except ValueError:
        return not is_json
    if is_json and not isinstance(body, dict):
        return False
    if isinstance(body, dict) and "accepted" in body:
        return type(body["accepted"]) is int and body["accepted"] == size
    return True


class SHCClient:
    def __init__(self, settings, limiter, http, wait=sleep):
        self.settings = settings
        self.limiter = limiter
        self.http = http
        self.wait = wait

    def submit(self, batch_id, patients, *, scenario=None, event=lambda status: None):
        config = self.settings
        body = {"patients": [patient.model_dump(mode="json") for patient in patients]}
        key = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        headers = {
            "Authorization": f"Bearer {config.shc_api_token.get_secret_value()}",
            "Idempotency-Key": key if scenario is None else f"{scenario}:{batch_id}:{key}",
        }
        if scenario is not None:
            mock_scenario = scenario.split(":", 1)[0]
            if mock_scenario == "partial":
                mock_scenario = "rejection" if batch_id == 1 else "success"
            headers["X-Mock-Scenario"] = mock_scenario
        events = []
        ambiguous_attempt = False
        outcome = "uncertain"
        for attempt in range(config.max_retries + 1):
            self.limiter.acquire()
            retry_after = None
            try:
                response = self.http.post(config.shc_api_url, headers=headers, json=body)
                status = response.status_code
                retry_after = response.headers.get("Retry-After")
            except httpx.RequestError:
                status = None
            events.append(status)
            event(status)
            if status in {200, 201, 204}:
                if acknowledges_batch(response, len(patients)):
                    outcome = "accepted"
                break
            retryable = status is None or status == 429 or 500 <= status < 600
            ambiguous_attempt |= status is None or (status is not None and status >= 500)
            if not retryable:
                if not ambiguous_attempt and status is not None and 400 <= status < 500:
                    outcome = "rejected"
                break
            if attempt == config.max_retries:
                if not ambiguous_attempt:
                    outcome = "rejected"
                break
            delay = retry_delay(
                attempt, retry_after, config.retry_base_delay, config.retry_max_delay,
            )
            if delay > config.retry_max_delay:
                if not ambiguous_attempt:
                    outcome = "rejected"
                break
            self.wait(delay)
        return BatchResult(batch_id=batch_id, records=len(patients), events=events, outcome=outcome)
