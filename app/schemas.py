from datetime import date, datetime, time

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.config import get_settings
from app.models import AppointmentStatus, Role


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Usuários e autenticação ----------
class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)  # bcrypt usa no máximo 72 bytes


class UserOut(ORM):
    id: int
    name: str
    email: EmailStr
    role: Role


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- Serviços ----------
class ServiceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    duration_minutes: int = Field(gt=0, le=480)
    price_cents: int = Field(ge=0)


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    duration_minutes: int | None = Field(default=None, gt=0, le=480)
    price_cents: int | None = Field(default=None, ge=0)
    active: bool | None = None


class ServiceOut(ORM):
    id: int
    name: str
    duration_minutes: int
    price_cents: int
    active: bool


# ---------- Profissionais ----------
class ProfessionalCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class ProfessionalUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    active: bool | None = None


class ProfessionalOut(ORM):
    id: int
    name: str
    active: bool


# ---------- Horário de funcionamento ----------
class BusinessHoursItem(ORM):
    weekday: int = Field(ge=0, le=6, description="0 = segunda ... 6 = domingo")
    opens_at: time
    closes_at: time

    @model_validator(mode="after")
    def check_range(self) -> "BusinessHoursItem":
        if self.opens_at >= self.closes_at:
            raise ValueError("opens_at deve ser antes de closes_at")
        return self


class BusinessHoursIn(BaseModel):
    days: list[BusinessHoursItem] = Field(max_length=7)

    @model_validator(mode="after")
    def unique_weekdays(self) -> "BusinessHoursIn":
        weekdays = [d.weekday for d in self.days]
        if len(weekdays) != len(set(weekdays)):
            raise ValueError("cada dia da semana só pode aparecer uma vez")
        return self


# ---------- Disponibilidade e agendamentos ----------
class AvailabilityOut(BaseModel):
    date: date
    service_id: int
    professional_id: int
    slots: list[datetime]


class AppointmentCreate(BaseModel):
    service_id: int
    professional_id: int
    starts_at: AwareDatetime = Field(description="Data e hora com fuso, ex.: 2027-01-10T09:00:00-03:00")


class AppointmentOut(ORM):
    id: int
    client_id: int
    service: ServiceOut
    professional: ProfessionalOut
    starts_at: datetime
    ends_at: datetime
    status: AppointmentStatus

    @field_validator("starts_at", "ends_at")
    @classmethod
    def to_business_timezone(cls, value: datetime) -> datetime:
        # O banco devolve em UTC; a resposta sai no fuso do negócio (ex.: -03:00).
        return value.astimezone(get_settings().tz)
