"""Cadastros do negócio: serviços, profissionais e horário de funcionamento."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.deps import DB, AdminUser
from app.models import BusinessHours, Professional, Service
from app.schemas import (
    BusinessHoursIn,
    BusinessHoursItem,
    ProfessionalCreate,
    ProfessionalOut,
    ProfessionalUpdate,
    ServiceCreate,
    ServiceOut,
    ServiceUpdate,
)

router = APIRouter(tags=["catálogo"])


# ---------- Serviços ----------
@router.get("/services", response_model=list[ServiceOut])
def list_services(db: DB, include_inactive: bool = False) -> list[Service]:
    query = select(Service).order_by(Service.name)
    if not include_inactive:
        query = query.where(Service.active.is_(True))
    return list(db.scalars(query))


@router.post("/services", response_model=ServiceOut, status_code=status.HTTP_201_CREATED)
def create_service(data: ServiceCreate, db: DB, _: AdminUser) -> Service:
    service = Service(**data.model_dump())
    db.add(service)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um serviço com este nome") from None
    db.refresh(service)
    return service


@router.patch("/services/{service_id}", response_model=ServiceOut)
def update_service(service_id: int, data: ServiceUpdate, db: DB, _: AdminUser) -> Service:
    service = db.get(Service, service_id)
    if service is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Serviço não encontrado")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(service, field, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um serviço com este nome") from None
    db.refresh(service)
    return service


# ---------- Profissionais ----------
@router.get("/professionals", response_model=list[ProfessionalOut])
def list_professionals(db: DB) -> list[Professional]:
    return list(db.scalars(select(Professional).where(Professional.active.is_(True)).order_by(Professional.name)))


@router.post("/professionals", response_model=ProfessionalOut, status_code=status.HTTP_201_CREATED)
def create_professional(data: ProfessionalCreate, db: DB, _: AdminUser) -> Professional:
    professional = Professional(name=data.name)
    db.add(professional)
    db.commit()
    db.refresh(professional)
    return professional


@router.patch("/professionals/{professional_id}", response_model=ProfessionalOut)
def update_professional(professional_id: int, data: ProfessionalUpdate, db: DB, _: AdminUser) -> Professional:
    professional = db.get(Professional, professional_id)
    if professional is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profissional não encontrado")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(professional, field, value)
    db.commit()
    db.refresh(professional)
    return professional


# ---------- Horário de funcionamento ----------
@router.get("/business-hours", response_model=list[BusinessHoursItem])
def get_business_hours(db: DB) -> list[BusinessHours]:
    return list(db.scalars(select(BusinessHours).order_by(BusinessHours.weekday)))


@router.put("/business-hours", response_model=list[BusinessHoursItem])
def replace_business_hours(data: BusinessHoursIn, db: DB, _: AdminUser) -> list[BusinessHours]:
    """Substitui a semana inteira. Dia que não vier na lista fica fechado."""
    db.execute(delete(BusinessHours))
    db.add_all(BusinessHours(**day.model_dump()) for day in data.days)
    db.commit()
    return list(db.scalars(select(BusinessHours).order_by(BusinessHours.weekday)))
