from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from random import uniform


def retry_delay(attempt, retry_after, base, maximum, jitter=uniform):
    ceiling = min(maximum, base * 2**attempt)
    backoff = jitter(ceiling / 2, ceiling)
    if retry_after:
        try:
            return max(backoff, int(retry_after))
        except ValueError:
            try:
                date = parsedate_to_datetime(retry_after)
                if date.tzinfo is None:
                    date = date.replace(tzinfo=UTC)
                return max(backoff, (date - datetime.now(UTC)).total_seconds())
            except (ValueError, TypeError, OverflowError):
                pass
    return backoff
