import argparse
import json
import logging
import sys
from pathlib import Path

import httpx

from app.config import Settings
from app.etl.pipeline import execute, prepare
from app.etl.reporter import write_artifacts
from app.integrations.rate_limiter import RateLimiter
from app.integrations.shc_client import SHCClient
from app.models import Status


class JsonFormatter(logging.Formatter):
    def format(self, record):
        fields = {
            key: getattr(record, key) for key in ("batch", "http_status", "outcome")
            if hasattr(record, key)
        }
        return json.dumps({"event": record.getMessage(), "level": record.levelname, **fields})


def main(argv=None):
    parser = argparse.ArgumentParser(description="Migrate legacy patient data")
    parser.add_argument("--input", dest="csv_path", type=Path)
    parser.add_argument("--output", dest="output_dir", type=Path)
    parser.add_argument("--batch-size", type=int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        config = Settings.from_env(**{
            name: getattr(args, name) for name in ("csv_path", "output_dir", "batch_size")
            if getattr(args, name) is not None
        })
        if not args.dry_run and not config.shc_api_token.get_secret_value():
            raise ValueError("SHC_API_TOKEN is required for ingestion")
    except ValueError:
        logging.error("invalid_configuration_check_environment_and_credentials")
        return 1
    try:
        with config.csv_path.open("rb") as source:
            migration = prepare(source.read(config.max_upload_size + 1), config)
        if args.dry_run:
            execute(migration, config)
        else:
            with httpx.Client(timeout=config.request_timeout, trust_env=False) as http:
                client = SHCClient(config, RateLimiter(config.rate_limit_per_second), http)
                execute(migration, config, client)
        write_artifacts(config.output_dir, migration)
    except (ValueError, OSError):
        logging.error("migration_aborted_check_input_encoding_headers_limits_and_output_access")
        return 1

    result = migration.summary
    print(
        f"{result.status}: {result.raw} source, {result.normalized} normalized, "
        f"{result.duplicates} duplicates removed, "
        f"{result.validation_failures} validation failures, "
        f"{result.accepted} accepted, {result.rejected} rejected, {result.uncertain} uncertain."
    )
    return 0 if result.status == Status.COMPLETED else 2


if __name__ == "__main__":
    sys.exit(main())
