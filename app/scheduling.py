"""Regras de agenda sem acesso ao banco: fáceis de testar isoladamente."""

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


class BookingError(Exception):
    """Erro de regra de negócio, convertido em resposta HTTP pelo handler em app.main."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    """Intervalos semiabertos [início, fim): um atendimento que termina às 10h
    não conflita com outro que começa às 10h."""
    return a_start < b_end and b_start < a_end


def is_aligned(moment: datetime, slot_minutes: int) -> bool:
    return moment.minute % slot_minutes == 0 and moment.second == 0 and moment.microsecond == 0


def fits_business_hours(start: datetime, end: datetime, opens_at: time, closes_at: time) -> bool:
    """start e end já devem estar no fuso do negócio."""
    return start.date() == end.date() and opens_at <= start.time() and end.time() <= closes_at


def candidate_slots(
    day: date,
    opens_at: time,
    closes_at: time,
    duration: timedelta,
    slot_minutes: int,
    tz: ZoneInfo,
) -> list[datetime]:
    """Todos os inícios possíveis no dia, alinhados à grade, que terminam até o fechamento."""
    step = timedelta(minutes=slot_minutes)
    current = datetime.combine(day, opens_at, tzinfo=tz)
    closing = datetime.combine(day, closes_at, tzinfo=tz)
    # Se abrir num horário "quebrado" (ex.: 08:10), começa no próximo ponto da grade.
    while not is_aligned(current, slot_minutes):
        current = current.replace(second=0, microsecond=0) + timedelta(minutes=1)
    slots = []
    while current + duration <= closing:
        slots.append(current)
        current += step
    return slots


def free_slots(
    candidates: Iterable[datetime],
    duration: timedelta,
    busy: Iterable[tuple[datetime, datetime]],
    now: datetime,
) -> list[datetime]:
    busy = list(busy)
    return [
        start
        for start in candidates
        if start > now and not any(overlaps(start, start + duration, b_start, b_end) for b_start, b_end in busy)
    ]
