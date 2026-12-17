from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from app import booking
from app.config import get_settings
from app.deps import DB, CurrentUser
from app.models import Appointment, AppointmentStatus, Role
from app.schemas import AppointmentCreate, AppointmentOut, AvailabilityOut

router = APIRouter(tags=["agenda"])


@router.get("/availability", response_model=AvailabilityOut)
def get_availability(service_id: int, professional_id: int, day: date, db: DB) -> AvailabilityOut:
    """Horários livres de um profissional para um serviço num dia (no fuso do negócio)."""
    slots = booking.availability(db, service_id, professional_id, day)
    return AvailabilityOut(date=day, service_id=service_id, professional_id=professional_id, slots=slots)


@router.post("/appointments", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def create_appointment(data: AppointmentCreate, db: DB, user: CurrentUser) -> Appointment:
    return booking.create_appointment(db, user, data.service_id, data.professional_id, data.starts_at)


@router.get("/appointments", response_model=list[AppointmentOut])
def list_appointments(
    db: DB,
    user: CurrentUser,
    day: date | None = None,
    status_filter: AppointmentStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[Appointment]:
    """Cliente vê só os próprios agendamentos; administrador vê todos."""
    query = select(Appointment).order_by(Appointment.starts_at).limit(limit).offset(offset)
    if user.role != Role.admin:
        query = query.where(Appointment.client_id == user.id)
    if status_filter is not None:
        query = query.where(Appointment.status == status_filter)
    if day is not None:
        tz = get_settings().tz
        start = datetime.combine(day, time.min, tzinfo=tz)
        query = query.where(Appointment.starts_at >= start, Appointment.starts_at < start + timedelta(days=1))
    return list(db.scalars(query))


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appointment(appointment_id: int, db: DB, user: CurrentUser) -> Appointment:
    return booking.cancel_appointment(db, appointment_id, user)
