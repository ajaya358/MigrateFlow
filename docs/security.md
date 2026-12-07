# Security and data handling

The default demo accepts only the bundled synthetic CSV. The API never accepts a caller-provided SHC endpoint or credential. Jobs are scoped to their sessions and download URLs are matched against an artifact allowlist. Session and job API responses disable caching. In the unauthenticated local console, the browser stores a random job-ownership capability in tab storage.

The normalized CSV prefixes formula-like text with an apostrophe for spreadsheet safety. This can appear as a literal character in programmatic CSV consumers, including on international phone numbers starting with a plus sign. Use the normalized JSON for the unescaped values. Numeric balances, including negative amounts, are exported as numbers. The raw sample remains unchanged.

The process retains at most 24 jobs and six jobs per session. Jobs expire after 30 minutes. Create and session endpoints share an in-process window of 20 setup requests per minute per observed client IP and a bounded address table. The server cleans up expired jobs periodically and on access. Demo executions stop scheduling new batches beyond the execution budget. These controls are per process.

Custom uploads require `APP_ENV=local` and either `ALLOW_CUSTOM_UPLOADS=true` or an authorized `DEMO_MODE=false` setup. The startup scripts bind to loopback and enable uploads with the simulator. Production ignores the upload opt-in and returns HTTP 403 for a custom CSV. Use trusted network access in any local mode. The endpoint streams input to a configured cap, accepts sanitized filenames as metadata, and returns safe diagnostics. Logs contain job and batch state rather than full payloads or authorization headers. JSON artifacts contain patient values. Apply filesystem ACLs on Windows and dedicated output directory permissions on Linux. Use TLS for any non-loopback access.

Production use with real patient data requires organizational authentication and authorization, network controls, managed secret storage, encrypted persistence and backups, retention/deletion policies, audit and monitoring, abuse controls at ingress, and a reviewed data handling agreement.

## Reviewer authentication

The hosted dashboard requires a reviewer session. The browser sends an HttpOnly, Secure, SameSite=Lax first-party cookie to Next.js. The same-origin proxy accepts only its enumerated migration and authentication routes, rejects writes from other origins, and forwards the server-issued session as a bearer credential to FastAPI. FastAPI independently protects `/api/v1/*`, with the sign-in endpoint available for credential verification. `/health` and read-only API documentation remain public.

FastAPI verifies a salted PBKDF2-HMAC-SHA256 password verifier and stores hashes of random session identifiers in process memory. Sessions last eight hours and logout invalidates the server-side identifier. Each authenticated session has isolated migration ownership. Protected API responses and dashboard navigation use private or no-store caching directives. Production continues to reject custom CSV uploads.

A single process limits sign-in attempts globally and owns the session and demo-job state. Restarts invalidate sessions and clear rate-limit and job state. This reviewer access is for the synthetic assessment demo. [Provisioning and recovery](deployment.md#reviewer-authentication)
