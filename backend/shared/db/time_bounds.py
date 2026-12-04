"""Timezone-aware day bounds so btree indexes on created_at stay usable."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.utils import timezone


def local_day_bounds(day: date | None = None) -> tuple[datetime, datetime]:
    """Return [start, end) instants covering `day` in the active timezone."""
    day = day or timezone.localdate()
    start = timezone.make_aware(datetime.combine(day, time.min))
    return start, start + timedelta(days=1)


def parse_date_range_bounds(
    from_value: str | None,
    to_value: str | None,
) -> tuple[datetime | None, datetime | None]:
    """Parse YYYY-MM-DD query params into [start, end) datetimes."""
    from django.utils.dateparse import parse_date

    start = None
    end = None
    if from_value:
        parsed = parse_date(from_value)
        if parsed:
            start, _ = local_day_bounds(parsed)
    if to_value:
        parsed = parse_date(to_value)
        if parsed:
            _, end = local_day_bounds(parsed)
    return start, end
