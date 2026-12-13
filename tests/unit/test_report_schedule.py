"""Daily report-time helpers keep the local wall clock across DST."""

from datetime import UTC, datetime

import pytest

from app.services.report_schedule import (
    advance_report_schedule,
    format_report_time,
    next_daily_send_at,
    parse_report_time,
)


def test_parse_report_time() -> None:
    assert parse_report_time("06:30") == (6, 30)


@pytest.mark.parametrize("value", ["6:30", "24:00", "12:60", ""])
def test_parse_report_time_rejects_invalid(value: str) -> None:
    with pytest.raises(ValueError, match="Invalid report time"):
        parse_report_time(value)


def test_next_send_at_today_when_still_ahead() -> None:
    now = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)

    result = next_daily_send_at("20:00", "Europe/Warsaw", now)

    assert result == datetime(2026, 12, 13, 19, 0, tzinfo=UTC)


def test_next_send_at_moves_to_tomorrow_when_passed() -> None:
    now = datetime(2026, 12, 13, 20, 0, tzinfo=UTC)

    result = next_daily_send_at("20:00", "Europe/Warsaw", now)

    assert result == datetime(2026, 12, 14, 19, 0, tzinfo=UTC)


def test_next_send_at_keeps_local_hour_across_dst() -> None:
    now = datetime(2026, 3, 28, 12, 0, tzinfo=UTC)

    result = next_daily_send_at("06:00", "Europe/Warsaw", now)

    assert result == datetime(2026, 3, 29, 4, 0, tzinfo=UTC)
    assert format_report_time(result, "Europe/Warsaw") == "06:00"


def test_advance_daily_keeps_local_hour_across_dst() -> None:
    stored = datetime(2026, 3, 28, 5, 0, tzinfo=UTC)
    now = datetime(2026, 3, 28, 5, 1, tzinfo=UTC)

    result = advance_report_schedule(stored, 1440, "Europe/Warsaw", now)

    assert result == datetime(2026, 3, 29, 4, 0, tzinfo=UTC)
    assert format_report_time(result, "Europe/Warsaw") == "06:00"


def test_advance_fixed_interval() -> None:
    now = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)

    result = advance_report_schedule(now, 60, "Europe/Warsaw", now)

    assert result == datetime(2026, 12, 13, 11, 0, tzinfo=UTC)
