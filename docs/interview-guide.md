# Interview preparation

**Why Python and why no pandas?** Python offers typed models, mature HTTP tooling and a standard CSV parser that exposes row counts and malformed widths. Pandas adds a dependency and automatic type inference where the requirements call for explicit conversions.

**How did you handle the malformed CSV?** Preserve six known fields, validate the trailing UTC-aware timestamp, and join the middle fragments only if the amount matches the grouped balance grammar. The parser handles correctly quoted fields on its own.

**How are duplicates resolved?** Compare UTC datetimes, then physical source row number. If a newer version with an identifiable timestamp fails validation, withhold the older version and report the conflict.

**How do you interpret ambiguous dates?** Slashes mean month/day/year and day-first dates must use dashes. Full patterns and calendar parsing prevent guesses.

**How does the limiter work?** A lock protects timestamps in a one-second deque. Each initial request and retry must acquire a slot. The web service shares one limiter across job workers.

**Why exponential backoff?** Increasing waits with jitter reduce repeated pressure during outages. Retry-After is honored within the configured delay budget. Beyond the budget the client stops rather than retrying early.

**What happens on HTTP 400 or retry exhaustion?** A 400 records the batch rejection and moves to the next batch. Exhausted transport errors or 5xx responses are recorded as uncertain delivery. A 401 or 403 also prevents later batches from being sent.

**How can you demonstrate partial delivery?** Select the partial-success simulator scenario and use batch size four for the sample. The first batch returns HTTP 400 and the second succeeds. The report shows four rejected and three accepted.

**What if the POST succeeded but the response was lost?** The same content yields the same idempotency key on a retry. The local simulator replays successful requests. Live SHC needs documented idempotency or reconciliation before any ambiguous batch is resubmitted.

**Why a non-root Docker user?** It reduces privileges within the container and limits which mounted paths the process can write to. The owner of the host output directory still controls access.

**How would you process one million patients?** Stream source records into durable staging, index patient ID and timestamp, deduplicate in the staging store, and walk deterministic batches with checkpoints and replay protection.

**How would you add durable jobs?** Store metadata, leases and batch acknowledgments in a transactional database. Use durable object storage for artifacts and a queue or worker with lease recovery.

**How would you protect real patient data?** Deploy behind organizational authentication, enforce data access and retention policies, protect storage and transit, and agree on audit and reconciliation requirements with the client.

**Why build a frontend?** Evaluators can inspect the actual processing decisions and exercise retry and rejection behavior. The standalone assessment CLI remains independently usable.

**How would you integrate the actual SHC API?** Obtain the payload and acknowledgment specification, credential details, limits and idempotency guarantees. Adapt the isolated client serialization and validate against approved fixtures in an authorized test environment.
