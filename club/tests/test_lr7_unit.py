from datetime import date, datetime

import pytest
from django.utils import timezone

from club import queries


def test_t01_single_day_ends_at_next_midnight():
    day = date(2026, 6, 10)

    start, stop = queries.date_bounds(day, day)

    assert start == timezone.make_aware(datetime(2026, 6, 10))
    assert stop == timezone.make_aware(datetime(2026, 6, 11))


def test_t02_reversed_dates_are_rejected():
    with pytest.raises(ValueError):
        queries.date_bounds(date(2026, 6, 11), date(2026, 6, 10))
