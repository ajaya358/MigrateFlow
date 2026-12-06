import csv
import io
import json
import os
import re
import tempfile
from decimal import Decimal

from .extractor import HEADERS

ARTIFACTS = ("normalized_records.json", "failed_records.json", "migration_report.json")
NORMALIZED_CSV = "normalized_patients.csv"
FORMULA = re.compile(r"^[\s\x00-\x1f\ufeff]*[=+\-@＝＋－＠]")


def dump_models(models):
    return [model.model_dump(mode="json") for model in models]


def normalized_csv(migration):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=HEADERS)
    writer.writeheader()
    for patient in migration.patients:
        row = patient.model_dump(mode="json")
        for field, value in row.items():
            if isinstance(value, str) and (
                value.startswith(("\t", "\r", "\n")) or FORMULA.match(value)
            ):
                row[field] = "'" + value
        whole, _, fraction = format(Decimal(str(patient.account_balance)), "f").partition(".")
        row["account_balance"] = f"{whole}.{fraction.ljust(2, '0')}"
        writer.writerow(row)
    return output.getvalue()


def artifacts(migration):
    return {
        ARTIFACTS[0]: dump_models(migration.patients),
        ARTIFACTS[1]: dump_models(migration.failures),
        ARTIFACTS[2]: {
            "summary": migration.summary.model_dump(mode="json"),
            "anomalies": dump_models(migration.anomalies),
            "duplicates": dump_models(migration.duplicates),
            "batches": dump_models(migration.batches),
        },
    }


def write_artifacts(directory, migration):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name, content in artifacts(migration).items():
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, delete=False,
        ) as handle:
            temporary = handle.name
            try:
                json.dump(content, handle, indent=2, ensure_ascii=False, allow_nan=False)
                handle.write("\n")
                handle.close()
                os.replace(temporary, directory / name)
            finally:
                if os.path.exists(temporary):
                    handle.close()
                    os.unlink(temporary)
