from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routers import appointments, auth, catalog
from app.scheduling import BookingError

app = FastAPI(
    title="Agenda API",
    description=(
        "API de agendamentos para pequenos negócios (salão, barbearia, clínica). "
        "Clientes consultam horários livres e agendam; administradores cadastram "
        "serviços, profissionais e o horário de funcionamento."
    ),
    version="1.0.0",
)


@app.exception_handler(BookingError)
def booking_error_handler(_: Request, exc: BookingError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/health", tags=["infra"])
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(appointments.router)
