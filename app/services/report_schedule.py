"""Daily report-schedule helpers.

Times are entered as local wall-clock values and stored as timezone-aware UTC
instants, so a schedule keeps the requested local hour across DST changes.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

_TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
DAILY_INTERVAL_MINUTES = 1440


def parse_report_time(value: str) -> tuple[int, int]:
    """Parse an ``HH:MM`` report time.

    :param value: Local wall-clock time.
    :type value: str
    :returns: Hour and minute.
    :rtype: tuple[int, int]
    :raises ValueError: When the value is not a valid ``HH:MM`` time.
    """
    match = _TIME_PATTERN.match(value.strip())
    if match is None:
        raise ValueError(f"Invalid report time: {value!r}")
    return int(match.group(1)), int(match.group(2))


def next_daily_send_at(
    time_of_day: str,
    timezone: str,
    now: datetime | None = None,
) -> datetime:
    """Return the next UTC instant for a daily local time.

    :param time_of_day: Local wall-clock time in ``HH:MM`` form.
    :type time_of_day: str
    :param timezone: IANA timezone name used to interpret the local time.
    :type timezone: str
    :param now: Reference instant, defaults to the current UTC time.
    :type now: datetime | None
    :returns: Next occurrence of the local time as a UTC instant.
    :rtype: datetime
    :raises ValueError: When the time is malformed.
    """
    hour, minute = parse_report_time(time_of_day)
    zone = ZoneInfo(timezone)
    current = (now or datetime.now(UTC)).astimezone(zone)
    candidate = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= current:
        candidate += timedelta(days=1)
    return candidate.astimezone(UTC)


def format_report_time(instant: datetime, timezone: str) -> str:
    """Format a stored instant as the local ``HH:MM`` wall-clock time.

    :param instant: Stored timezone-aware instant.
    :type instant: datetime
    :param timezone: IANA timezone name used for display.
    :type timezone: str
    :returns: Local time in ``HH:MM`` form.
    :rtype: str
    """
    return instant.astimezone(ZoneInfo(timezone)).strftime("%H:%M")


def advance_report_schedule(
    next_send_at: datetime,
    interval_minutes: int,
    timezone: str,
    now: datetime | None = None,
) -> datetime:
    """Return the next instant after a schedule fires.

    Daily schedules keep their local wall-clock time across DST changes;
    other intervals advance by a fixed number of minutes.

    :param next_send_at: Instant that just fired.
    :type next_send_at: datetime
    :param interval_minutes: Configured interval in minutes.
    :type interval_minutes: int
    :param timezone: IANA timezone name used for daily schedules.
    :type timezone: str
    :param now: Reference instant, defaults to the current UTC time.
    :type now: datetime | None
    :returns: Next UTC instant.
    :rtype: datetime
    """
    reference = now or datetime.now(UTC)
    if interval_minutes == DAILY_INTERVAL_MINUTES:
        local_time = format_report_time(next_send_at, timezone)
        return next_daily_send_at(local_time, timezone, reference)
    return reference + timedelta(minutes=interval_minutes)
