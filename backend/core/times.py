"""Times leave the backend as in JavaScript: UTC with milliseconds, extra digits cut off."""
from datetime import datetime, timedelta, timezone

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
MILLISECOND = timedelta(milliseconds=1)


def iso(d: datetime) -> str:
    d = d.astimezone(timezone.utc)
    return f"{d:%Y-%m-%dT%H:%M:%S}.{d.microsecond // 1000:03d}Z"


def to_ms(d: datetime) -> int:
    return (d - EPOCH) // MILLISECOND


def from_ms(ms: int) -> datetime:
    """Whole milliseconds, without the rounding errors of a float timestamp."""
    try:
        return EPOCH + timedelta(milliseconds=ms)
    except OverflowError:
        return datetime.max.replace(tzinfo=timezone.utc)
