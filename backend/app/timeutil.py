from datetime import datetime, timezone


def utc_iso(dt: datetime | None) -> str | None:
    """ISO text that always says it is UTC. SQLite hands back naive datetimes, and a browser reads a bare
    '2026-12-17T17:37:12' as *local* time, which showed 5:37 PM for an update that ran at 11:07 PM India time."""
    if dt is None:
        return None
    return (dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)).isoformat()
