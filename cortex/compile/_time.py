from datetime import datetime

SCHEMA_VERSION = 1
DWELL_CAP_SECONDS = 90
SESSION_GAP_SECONDS = 300
FLICKER_MERGE_SECONDS = 20


def elapsed_seconds(started_at: datetime, ended_at: datetime) -> int:
    elapsed = int((ended_at - started_at).total_seconds())
    return min(max(elapsed, 0), DWELL_CAP_SECONDS)
