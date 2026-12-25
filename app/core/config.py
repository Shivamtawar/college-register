import os
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

API_PREFIX = "/api/v1"

# Times are stored in UTC and shown in this zone.
TIMEZONE = ZoneInfo(os.getenv("APP_TIMEZONE", "Asia/Kolkata"))
SEED_DATA = os.getenv("SEED_DATA", "true").lower() == "true"


def utcnow() -> datetime:
    return datetime.now(UTC)
