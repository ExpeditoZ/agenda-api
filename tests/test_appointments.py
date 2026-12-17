from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from conftest import at, next_weekday
from fastapi.testclient import TestClient

from app import booking
from app.db import SessionLocal
from app.main import app
from app.models import Appointment, AppointmentStatus, User

MONDAY = 0
SUNDAY = 6


def book(client, headers, business, starts_at):
    return client.post("/appointments", json={**business, "starts_at": starts_at}, headers=headers)


def test_availability_lists_free_slots(client, business):
    day = next_weekday(MONDAY)
    response = client.get("/availability", params={**business, "day": day.isoformat()})
    assert response.status_code == 200
    slots = response.json()["slots"]
    # 09:00 até 17:00 (último corte de 60 min termina às 18:00), de 15 em 15 minutos.
    assert len(slots) == 33
    assert slots[0].startswith(f"{day.isoformat()}T09:00:00")
    assert slots[-1].startswith(f"{day.isoformat()}T17:00:00")


def test_closed_day_has_no_slots(client, business):
    response = client.get("/availability", params={**business, "day": next_weekday(SUNDAY).isoformat()})
    assert response.json()["slots"] == []


def test_book_and_slot_disappears(client, business, maria):
    day = next_weekday(MONDAY)
    response = book(client, maria, business, at(day, 10))
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "scheduled"
    assert body["service"]["name"] == "Corte"
    assert body["ends_at"].startswith(f"{day.isoformat()}T11:00:00")

    slots = client.get("/availability", params={**business, "day": day.isoformat()}).json()["slots"]
    times = {s[11:16] for s in slots}
    # 09:15 a 10:45 colidem com 10:00-11:00; 09:00 (termina 10:00) e 11:00 continuam livres.
    assert times.isdisjoint({"09:15", "09:30", "09:45", "10:00", "10:15", "10:30", "10:45"})
    assert {"09:00", "11:00"} <= times


def test_overlapping_booking_is_rejected(client, business, maria, joao):
    day = next_weekday(MONDAY)
    assert book(client, maria, business, at(day, 10)).status_code == 201
    conflict = book(client, joao, business, at(day, 10, 30))
    assert conflict.status_code == 409
    # Encostado no fim do anterior pode.
    assert book(client, joao, business, at(day, 11)).status_code == 201


def test_other_professional_is_free(client, admin, business, maria, joao):
    day = next_weekday(MONDAY)
    other = client.post("/professionals", json={"name": "Bruna"}, headers=admin).json()
    assert book(client, maria, business, at(day, 10)).status_code == 201
    response = book(client, joao, {**business, "professional_id": other["id"]}, at(day, 10))
    assert response.status_code == 201


def test_booking_rules(client, business, maria):
    monday = next_weekday(MONDAY)
    assert book(client, maria, business, at(monday, 8)).status_code == 422  # antes de abrir
    assert book(client, maria, business, at(monday, 17, 30)).status_code == 422  # passa do fechamento
    assert book(client, maria, business, at(monday, 10, 10)).status_code == 422  # fora da grade de 15 min
    assert book(client, maria, business, at(next_weekday(SUNDAY), 10)).status_code == 422  # fechado
    past = next_weekday(MONDAY, weeks_ahead=-2)
    assert book(client, maria, business, at(past, 10)).status_code == 422
    naive = client.post("/appointments", json={**business, "starts_at": f"{monday}T10:00:00"}, headers=maria)
    assert naive.status_code == 422  # horário sem fuso é ambíguo


def test_booking_requires_login(client, business):
    response = client.post("/appointments", json={**business, "starts_at": at(next_weekday(MONDAY), 10)})
    assert response.status_code == 401


def test_inactive_service_cannot_be_booked(client, admin, business, maria):
    client.patch(f"/services/{business['service_id']}", json={"active": False}, headers=admin)
    assert book(client, maria, business, at(next_weekday(MONDAY), 10)).status_code == 404


def test_clients_see_only_their_own_appointments(client, admin, business, maria, joao):
    day = next_weekday(MONDAY)
    book(client, maria, business, at(day, 9))
    book(client, joao, business, at(day, 10))

    assert len(client.get("/appointments", headers=maria).json()) == 1
    assert len(client.get("/appointments", headers=joao).json()) == 1
    assert len(client.get("/appointments", headers=admin).json()) == 2
    assert len(client.get("/appointments", params={"day": day.isoformat()}, headers=admin).json()) == 2
    other_day = (day + timedelta(days=1)).isoformat()
    assert client.get("/appointments", params={"day": other_day}, headers=admin).json() == []


def test_cancel_frees_the_slot(client, business, maria, joao):
    day = next_weekday(MONDAY)
    appointment = book(client, maria, business, at(day, 10)).json()

    cancelled = client.post(f"/appointments/{appointment['id']}/cancel", headers=maria)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.post(f"/appointments/{appointment['id']}/cancel", headers=maria).status_code == 409

    assert book(client, joao, business, at(day, 10)).status_code == 201
    filtered = client.get("/appointments", params={"status": "cancelled"}, headers=maria).json()
    assert [a["id"] for a in filtered] == [appointment["id"]]


def test_client_cannot_cancel_someone_elses(client, admin, business, maria, joao):
    appointment = book(client, maria, business, at(next_weekday(MONDAY), 10)).json()
    assert client.post(f"/appointments/{appointment['id']}/cancel", headers=joao).status_code == 404
    assert client.post(f"/appointments/{appointment['id']}/cancel", headers=admin).status_code == 200


def test_late_cancellation_rule(client, admin, business, maria):
    appointment = book(client, maria, business, at(next_weekday(MONDAY), 10)).json()
    starts_at = datetime.fromisoformat(appointment["starts_at"])

    with SessionLocal() as db:
        user = db.get(User, appointment["client_id"])
        one_hour_before = starts_at - timedelta(hours=1)
        try:
            booking.cancel_appointment(db, appointment["id"], user, now=one_hour_before)
            raise AssertionError("deveria recusar cancelamento com menos de 2 horas")
        except booking.BookingError as exc:
            assert exc.status_code == 422

    # O administrador pode cancelar mesmo em cima da hora.
    assert client.post(f"/appointments/{appointment['id']}/cancel", headers=admin).status_code == 200


def test_concurrent_bookings_only_one_wins(business, maria, joao):
    """Dois clientes tentam o mesmo horário ao mesmo tempo: só um consegue."""
    starts_at = at(next_weekday(MONDAY), 15)

    def attempt(headers):
        with TestClient(app) as c:
            return book(c, headers, business, starts_at).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(attempt, [maria, joao] * 4))

    assert codes.count(201) == 1
    assert codes.count(409) == 7
    with SessionLocal() as db:
        scheduled = db.query(Appointment).filter(Appointment.status == AppointmentStatus.scheduled).count()
    assert scheduled == 1


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/openapi.json").status_code == 200
