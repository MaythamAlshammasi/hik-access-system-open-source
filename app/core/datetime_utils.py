from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def ensure_aware_utc(dt: datetime) -> datetime:
    """Ensure a datetime is timezone-aware and normalized to UTC.
    If naive, assume it represents UTC. If aware, convert to UTC.
    """
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_local(dt: datetime, timezone_name: str = "Asia/Riyadh") -> datetime:
    """Convert a UTC-normalized datetime to the given timezone.
    If naive, assume it is already UTC.
    """
    aware = ensure_aware_utc(dt)
    return aware.astimezone(ZoneInfo(timezone_name))
