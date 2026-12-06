import hashlib
import json
import os
from collections import OrderedDict, deque
from secrets import compare_digest
from threading import Lock
from time import monotonic

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.models import NormalizedPatientRecord

SCENARIOS = {
    "success": None, "rate_limit": 429, "unavailable": 503, "rejection": 400,
    "exhaustion": 503,
}


class Payload(BaseModel):
    patients: list[NormalizedPatientRecord] = Field(min_length=1, max_length=100)


def create_mock(token):
    app = FastAPI(title="Mock SHC API")
    lock = Lock()
    requests = deque()
    seen = OrderedDict()

    @app.get("/health")
    def health():
        return {"status": "ok", "mock": True}

    @app.post("/v1/patients")
    def ingest(
        payload: Payload, authorization: str = Header(""),
        idempotency_key: str = Header("", max_length=256),
        x_mock_scenario: str = Header("success"),
    ):
        if not compare_digest(authorization.encode(), f"Bearer {token}".encode()):
            raise HTTPException(401, "Invalid bearer token")
        if x_mock_scenario not in SCENARIOS:
            raise HTTPException(400, "Unsupported mock scenario")
        body = json.dumps(payload.model_dump(mode="json"), sort_keys=True).encode()
        digest = hashlib.sha256(body).hexdigest()
        with lock:
            now = monotonic()
            while requests and requests[0] + 1 <= now:
                requests.popleft()
            if len(requests) >= 5:
                return JSONResponse({"detail": "Mock rate limit"}, 429, {"Retry-After": "1"})
            requests.append(now)
            cache_key = idempotency_key or f"{x_mock_scenario}:{digest}"
            previous = seen.get(cache_key)
            if previous and previous[0] != digest:
                raise HTTPException(409, "Idempotency key payload mismatch")
            if previous and previous[1]:
                return {"accepted": previous[1], "replayed": True}

            fault = SCENARIOS[x_mock_scenario]
            should_fail = fault and (
                previous is None or x_mock_scenario in {"rejection", "exhaustion"}
            )
            seen[cache_key] = (digest, 0 if should_fail else len(payload.patients))
            seen.move_to_end(cache_key)
            if len(seen) > 2048:
                seen.popitem(last=False)
            if should_fail:
                headers = {"Retry-After": "1"} if fault == 429 else None
                return JSONResponse({"detail": "Injected mock response"}, fault, headers)
            return {"accepted": len(payload.patients), "replayed": False}

    return app


app = create_mock(os.getenv("MOCK_SHC_TOKEN", "local-demo-token"))
