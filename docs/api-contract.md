# API contract

The proposed ingestion contract sends `POST /v1/patients` with a Bearer token and JSON containing a `patients` array. Each item contains patient ID, first and last name, DOB, nullable email and phone, finite numeric balance, and an ISO 8601 UTC modification timestamp.

Under the assumed contract, HTTP 200, 201, and 204 acknowledge a whole batch. If the response explicitly provides an `accepted` count, that count must match the batch size. A mismatch makes delivery uncertain and is not automatically replayed. A 400 records affected patients with the same batch-level reason. Other 4xx responses are handled as batch rejections unless an earlier uncertain attempt could already have delivered the batch. Any 401/403 stops later batches. Exhausted 5xx and transport failure are uncertain. The simulator validates the payload and returns a JSON acknowledgment.

When a success response declares a JSON media type, a malformed or non-object body also leaves the batch uncertain. A 204 acknowledgment can omit its body.

Retries use bounded exponential backoff with jitter and respect an applicable `Retry-After` as an additional minimum. A server wait above the configured bound stops retries. Failed or skipped records include patient ID, batch number and retained source row. Submitted failures also preserve the last available HTTP status. Use these identifiers with the input CSV, normalized records and batch attempt events to investigate and reconcile outcomes before retrying uncertain deliveries.

The client hashes canonical batch payloads for idempotency. Demo keys also include job/scenario and batch identity. The simulator caches up to 2,048 keys, returns a replay acknowledgment for successful repeats, and rejects conflicting payloads for the same key. Confirm exact payload, auth, per-record outcome and idempotency semantics before replacing the simulator with live SHC.

## Console API

Discover the full schema at `GET /docs` or `GET /openapi.json`. Start a session with `POST /api/v1/session` and pass its token as `X-Migration-Session`. Public endpoints include health, config and the sample CSV. Create a sample job with `POST /api/v1/migrations`. Local upload uses `?sample=false&filename=patients.csv` and a raw `text/csv` body.

The config response exposes the effective `uploads` capability. Local uploads use exactly the sample schema and share its validation and ingestion pipeline. Unsupported filenames, missing headers, and empty input return 422. The service returns 413 above the configured upload size. Valid CSV files with invalid patient rows create a reviewable job with row-level failures. Production returns 403 for custom uploads regardless of the upload opt-in.

Inspect job details, records and anomalies before running. Submit `POST /api/v1/migrations/{id}/run` with optional `batch_size`, `max_retries`, `dry_run` and `scenario`. It returns 202, and clients can poll the job. Final batches, report and downloads are available under the same job path. A foreign or expired job returns 404.

The demo `partial` scenario requires at least two batches. It returns HTTP 400 for the first batch and forwards subsequent batches to the simulator's success path. Session and job responses use `Cache-Control: no-store`.

The raw sample endpoint returns the source CSV exactly. A session owner can download `GET /api/v1/migrations/{id}/download/normalized_patients.csv` once at least one valid normalized record is ready. The UTF-8 CSV uses the original eight columns, one row per retained patient, ISO date and timestamp strings, and empty optional cells. The JSON artifacts continue to represent normalized data, failures, and execution outcomes as separate downloads.
