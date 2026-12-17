"""Os testes rodam contra um PostgreSQL de verdade (o travamento de linha e os
tipos de data com fuso não se comportam igual no SQLite).

- No CI: o workflow sobe um serviço postgres e define DATABASE_URL.
- Na sua máquina: defina DATABASE_URL (ex.: o banco do docker compose) ou
  instale o pacote opcional `pgserver`, que sobe um Postgres temporário.
"""

import os
from datetime import date, datetime, timedelta

import pytest

if "DATABASE_URL" not in os.environ:
    import pgserver  # dependência só de desenvolvimento

    _server = pgserver.get_server(os.path.join(os.path.dirname(__file__), "..", ".pgdata"), cleanup_mode="stop")
    _server.psql("DROP DATABASE IF EXISTS agenda_test;")
    _server.psql("CREATE DATABASE agenda_test;")
    os.environ["DATABASE_URL"] = _server.get_uri("agenda_test").replace("postgresql://", "postgresql+psycopg://")

os.environ.setdefault("JWT_SECRET", "segredo-de-teste-com-pelo-menos-32-bytes")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.cli import create_admin  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


@pytest.fixture(scope="session", autouse=True)
def database():
    cfg = Config(os.path.join(ROOT, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(ROOT, "migrations"))
    # Desce e sobe as migrações: garante que o downgrade também funciona.
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    with engine.begin() as conn:
        conn.execute(
            text("TRUNCATE appointments, business_hours, professionals, services, users RESTART IDENTITY CASCADE")
        )


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def auth_header(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post("/auth/login", data={"username": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def admin(client: TestClient) -> dict[str, str]:
    create_admin("Admin", "admin@agenda.dev", "senha-admin-123")
    return auth_header(client, "admin@agenda.dev", "senha-admin-123")


def register_client(client: TestClient, name: str, email: str) -> dict[str, str]:
    response = client.post("/auth/register", json={"name": name, "email": email, "password": "senha-cliente-1"})
    assert response.status_code == 201, response.text
    return auth_header(client, email, "senha-cliente-1")


@pytest.fixture
def maria(client: TestClient) -> dict[str, str]:
    return register_client(client, "Maria", "maria@exemplo.com")


@pytest.fixture
def joao(client: TestClient) -> dict[str, str]:
    return register_client(client, "João", "joao@exemplo.com")


@pytest.fixture
def business(client: TestClient, admin: dict[str, str]) -> dict[str, int]:
    """Barbearia aberta de segunda a sábado, 09h às 18h, com um corte de 60 min."""
    service = client.post(
        "/services", json={"name": "Corte", "duration_minutes": 60, "price_cents": 4000}, headers=admin
    ).json()
    professional = client.post("/professionals", json={"name": "Carlos"}, headers=admin).json()
    days = [{"weekday": d, "opens_at": "09:00", "closes_at": "18:00"} for d in range(6)]
    assert client.put("/business-hours", json={"days": days}, headers=admin).status_code == 200
    return {"service_id": service["id"], "professional_id": professional["id"]}


def next_weekday(weekday: int, weeks_ahead: int = 1) -> date:
    """Uma data futura no dia da semana pedido (0 = segunda)."""
    today = datetime.now(get_settings().tz).date()
    return today + timedelta(days=(weekday - today.weekday()) % 7 + 7 * weeks_ahead)


def at(day: date, hour: int, minute: int = 0) -> str:
    """Data/hora no fuso do negócio, em ISO 8601 com offset."""
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=get_settings().tz).isoformat()
