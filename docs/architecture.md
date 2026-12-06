# Architecture

The CLI and FastAPI job service use `prepare` and `execute` in the shared pipeline. Extraction uses a bounded byte buffer and the standard CSV parser. Normalization produces typed records and row-level diagnostics. Duplicate resolution compares UTC instants and preserves source line decisions. A shared SHC client sends deterministic batches and reports each attempt.

The host CLI resolves its defaults from the project directory: the synthetic CSV lives in `data/input` and generated reports live in `data/output`. The Compose definition lives in `infrastructure/docker` and resolves build contexts relative to that file.

The web job service scopes entries by a hash of the session capability. It reserves jobs under a lock and starts each job once. A worker owns mutable results during execution and publishes progress snapshots. The console polls job metadata and loads finalized reports when execution ends.

Compose uses a separate mock service. The default local and hosted demo share the mock ASGI application in process. Both adapters exercise the HTTP payload, authorization, retry, and result classification code paths.

CLI artifacts are written using temporary files and atomic per-file replacement. Treat the output directory as one execution's destination. The three files are not a transaction. The memory-based ETL scales within configured input bounds. Large migrations need durable staging, indexed deduplication, and a reconciliation protocol.
