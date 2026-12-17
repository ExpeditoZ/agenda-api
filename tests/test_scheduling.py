"""Testes das regras puras de agenda (não usam banco nem HTTP)."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.scheduling import candidate_slots, fits_business_hours, free_slots, is_aligned, overlaps

TZ = ZoneInfo("America/Fortaleza")
DAY = date(2027, 1, 11)


def dt(hour: int, minute: int = 0) -> datetime:
    return datetime(2027, 1, 11, hour, minute, tzinfo=TZ)


def test_overlaps_is_half_open():
    assert overlaps(dt(9), dt(10), dt(9, 30), dt(10, 30))
    assert overlaps(dt(9), dt(12), dt(10), dt(11))  # um dentro do outro
    assert not overlaps(dt(9), dt(10), dt(10), dt(11))  # encostados não conflitam
    assert not overlaps(dt(10), dt(11), dt(9), dt(10))


def test_is_aligned():
    assert is_aligned(dt(9, 15), 15)
    assert not is_aligned(dt(9, 10), 15)
    assert not is_aligned(dt(9).replace(second=30), 15)


def test_fits_business_hours():
    assert fits_business_hours(dt(9), dt(10), time(9), time(18))
    assert fits_business_hours(dt(17), dt(18), time(9), time(18))  # termina exatamente no fechamento
    assert not fits_business_hours(dt(8, 45), dt(9, 45), time(9), time(18))
    assert not fits_business_hours(dt(17, 30), dt(18, 30), time(9), time(18))


def test_candidate_slots_respect_closing_time():
    slots = candidate_slots(DAY, time(9), time(11), timedelta(minutes=60), 15, TZ)
    assert slots == [dt(9), dt(9, 15), dt(9, 30), dt(9, 45), dt(10)]


def test_candidate_slots_start_on_grid_when_opening_is_odd():
    slots = candidate_slots(DAY, time(8, 10), time(9, 30), timedelta(minutes=30), 15, TZ)
    assert slots[0] == dt(8, 15)
    assert slots[-1] == dt(9)


def test_free_slots_remove_busy_and_past():
    candidates = [dt(9), dt(9, 30), dt(10), dt(10, 30), dt(11)]
    busy = [(dt(10), dt(11))]
    now = dt(9, 15)
    result = free_slots(candidates, timedelta(minutes=30), busy, now)
    assert result == [dt(9, 30), dt(11)]
