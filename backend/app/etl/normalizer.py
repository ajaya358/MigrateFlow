import math
import re
from datetime import UTC, datetime
from decimal import Decimal

from app.models import DataAnomaly, NormalizedPatientRecord, RawPatientRecord

AMOUNT = re.compile(r"[$€]?[+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?")
DATE_FORMATS = {
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}": "%Y-%m-%d",
    r"[0-9]{2}/[0-9]{2}/[0-9]{4}": "%m/%d/%Y",
    r"[0-9]{2}-[0-9]{2}-[0-9]{4}": "%d-%m-%Y",
}
TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def timestamp(value: str) -> datetime:
    if not TIMESTAMP.fullmatch(value.strip()):
        raise ValueError("Invalid timezone-aware last_modified")
    try:
        return datetime.fromisoformat(value.strip()).astimezone(UTC)
    except (ValueError, OverflowError):
        raise ValueError("Invalid timezone-aware last_modified") from None


def balance(value: str) -> float:
    value = value.strip()
    if not AMOUNT.fullmatch(value):
        raise ValueError("Invalid account balance")
    result = float(Decimal(value.lstrip("$€").replace(",", "")))
    if not math.isfinite(result):
        raise ValueError("Invalid account balance")
    return result


def normalize(raw: RawPatientRecord):
    data = {key: value.strip() for key, value in raw.fields.items()}
    for key in ("patient_id", "first_name", "last_name"):
        if not data[key]:
            raise ValueError(f"Missing {key}")
    dob = data["dob"]
    try:
        pattern = next(fmt for regex, fmt in DATE_FORMATS.items() if re.fullmatch(regex, dob))
        birth_date = datetime.strptime(dob, pattern).date()
    except (ValueError, StopIteration):
        raise ValueError("Invalid date of birth") from None
    amount = balance(data["account_balance"])
    modified = timestamp(data["last_modified"])
    changes = []

    def note(category, before=None, after=None):
        changes.append(DataAnomaly(
            row=raw.row, category=category, reason=category.replace("_", " "),
            before=before, after=after,
        ))

    for contact in ("email", "phone"):
        if not data[contact]:
            note(f"missing_{contact}")
            data[contact] = None
    if dob != birth_date.isoformat():
        note("date_normalization", dob, birth_date.isoformat())
    if any(symbol in data["account_balance"] for symbol in "$€,"):
        note("currency_normalization", data["account_balance"], str(amount))
    data.update(dob=birth_date, account_balance=amount, last_modified=modified)
    return NormalizedPatientRecord.model_validate(data), changes
