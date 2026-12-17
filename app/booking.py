"""Casos de uso de agenda que acessam o banco."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import scheduling
from app.config import get_settings
from app.models import Appointment, AppointmentStatus, BusinessHours, Professional, Role, Service, User
from app.scheduling import BookingError


def _active_service(db: Session, service_id: int) -> Service:
    service = db.get(Service, service_id)
    if service is None or not service.active:
        raise BookingError(404, "Serviço não encontrado ou inativo")
    return service


def _busy_intervals(db: Session, professional_id: int, start: datetime, end: datetime):
    rows = db.execute(
        select(Appointment.starts_at, Appointment.ends_at).where(
            Appointment.professional_id == professional_id,
            Appointment.status == AppointmentStatus.scheduled,
            Appointment.starts_at < end,
            Appointment.ends_at > start,
        )
    )
    return [(row.starts_at, row.ends_at) for row in rows]


def availability(
    db: Session, service_id: int, professional_id: int, day: date, now: datetime | None = None
) -> list[datetime]:
    settings = get_settings()
    now = now or datetime.now(UTC)
    service = _active_service(db, service_id)
    professional = db.get(Professional, professional_id)
    if professional is None or not professional.active:
        raise BookingError(404, "Profissional não encontrado ou inativo")

    hours = db.get(BusinessHours, day.weekday())
    if hours is None:
        return []  # fechado neste dia

    duration = timedelta(minutes=service.duration_minutes)
    candidates = scheduling.candidate_slots(
        day, hours.opens_at, hours.closes_at, duration, settings.slot_minutes, settings.tz
    )
    if not candidates:
        return []
    busy = _busy_intervals(db, professional_id, candidates[0], candidates[-1] + duration)
    return scheduling.free_slots(candidates, duration, busy, now)


def create_appointment(
    db: Session,
    client: User,
    service_id: int,
    professional_id: int,
    starts_at: datetime,
    now: datetime | None = None,
) -> Appointment:
    settings = get_settings()
    now = now or datetime.now(UTC)
    service = _active_service(db, service_id)

    # Trava a linha do profissional até o commit. Dois pedidos simultâneos para o
    # mesmo profissional passam por aqui um de cada vez, então a checagem de
    # conflito abaixo não sofre condição de corrida.
    professional = db.execute(
        select(Professional).where(Professional.id == professional_id).with_for_update()
    ).scalar_one_or_none()
    if professional is None or not professional.active:
        raise BookingError(404, "Profissional não encontrado ou inativo")

    start = starts_at.astimezone(settings.tz)
    end = start + timedelta(minutes=service.duration_minutes)

    if start <= now:
        raise BookingError(422, "O horário precisa estar no futuro")
    if not scheduling.is_aligned(start, settings.slot_minutes):
        raise BookingError(422, f"O horário precisa começar em múltiplos de {settings.slot_minutes} minutos")
    hours = db.get(BusinessHours, start.weekday())
    if hours is None or not scheduling.fits_business_hours(start, end, hours.opens_at, hours.closes_at):
        raise BookingError(422, "Fora do horário de funcionamento")
    if _busy_intervals(db, professional_id, start, end):
        raise BookingError(409, "Horário indisponível para este profissional")

    appointment = Appointment(
        client_id=client.id,
        service_id=service.id,
        professional_id=professional.id,
        starts_at=start,
        ends_at=end,
    )
    db.add(appointment)
    db.commit()
    db.refresh(appointment)
    return appointment


def cancel_appointment(db: Session, appointment_id: int, user: User, now: datetime | None = None) -> Appointment:
    settings = get_settings()
    now = now or datetime.now(UTC)
    appointment = db.execute(
        select(Appointment).where(Appointment.id == appointment_id).with_for_update(of=Appointment)
    ).scalar_one_or_none()
    # Cliente não descobre se o agendamento de outra pessoa existe: 404 nos dois casos.
    if appointment is None or (user.role != Role.admin and appointment.client_id != user.id):
        raise BookingError(404, "Agendamento não encontrado")
    if appointment.status != AppointmentStatus.scheduled:
        raise BookingError(409, "Este agendamento já foi cancelado")
    if user.role != Role.admin and appointment.starts_at - now < timedelta(hours=settings.cancel_min_hours):
        raise BookingError(422, f"Cancelamento só com pelo menos {settings.cancel_min_hours} horas de antecedência")
    appointment.status = AppointmentStatus.cancelled
    db.commit()
    db.refresh(appointment)
    return appointment
