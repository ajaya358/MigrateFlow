# Security and data handling

The default demo accepts only the bundled synthetic CSV. The API never accepts a caller-provided SHC endpoint or credential. Jobs require a random-session capability for access, and download URLs are matched against an artifact allowlist. Session and job API responses disable caching. The browser stores the session in tab storage. Treat it as a credential.

The normalized CSV prefixes formula-like text with an apostrophe for spreadsheet safety. This can appear as a literal character in programmatic CSV consumers, including on international phone numbers starting with a plus sign. Use the normalized JSON for the unescaped values. Numeric balances, including negative amounts, are exported as numbers. The raw sample remains unchanged.

The process retains at most 24 jobs and six jobs per session. Jobs expire after 30 minutes. Create and session endpoints share an in-process window of 20 setup requests per minute per observed client IP and a bounded address table. The server cleans up expired jobs periodically and on access. Demo executions stop scheduling new batches beyond the execution budget. These controls are per process.

Custom uploads require `APP_ENV=local` and either `ALLOW_CUSTOM_UPLOADS=true` or an authorized `DEMO_MODE=false` setup. The startup scripts bind to loopback and enable uploads with the simulator. Production ignores the upload opt-in and returns HTTP 403 for a custom CSV. Use trusted network access in any local mode. The endpoint streams input to a configured cap, accepts sanitized filenames as metadata, and returns safe diagnostics. Logs contain job and batch state rather than full payloads or authorization headers. JSON artifacts contain patient values. Apply filesystem ACLs on Windows and dedicated output directory permissions on Linux. Use TLS for any non-loopback access.

Production use with real patient data requires organizational authentication and authorization, network controls, managed secret storage, encrypted persistence and backups, retention/deletion policies, audit and monitoring, abuse controls at ingress, and a reviewed data handling agreement.
