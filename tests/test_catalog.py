def test_admin_manages_services(client, admin):
    created = client.post(
        "/services", json={"name": "Barba", "duration_minutes": 30, "price_cents": 2500}, headers=admin
    )
    assert created.status_code == 201
    service_id = created.json()["id"]

    duplicate = client.post(
        "/services", json={"name": "Barba", "duration_minutes": 30, "price_cents": 0}, headers=admin
    )
    assert duplicate.status_code == 409

    updated = client.patch(f"/services/{service_id}", json={"price_cents": 3000}, headers=admin)
    assert updated.json()["price_cents"] == 3000

    client.patch(f"/services/{service_id}", json={"active": False}, headers=admin)
    assert client.get("/services").json() == []  # inativo some da lista pública
    assert len(client.get("/services", params={"include_inactive": True}).json()) == 1


def test_invalid_service_values(client, admin):
    response = client.post("/services", json={"name": "X1", "duration_minutes": 0, "price_cents": -1}, headers=admin)
    assert response.status_code == 422


def test_business_hours_replace_whole_week(client, admin):
    week = [{"weekday": d, "opens_at": "08:00", "closes_at": "12:00"} for d in range(5)]
    assert len(client.put("/business-hours", json={"days": week}, headers=admin).json()) == 5

    only_saturday = [{"weekday": 5, "opens_at": "09:00", "closes_at": "13:00"}]
    result = client.put("/business-hours", json={"days": only_saturday}, headers=admin).json()
    assert result == [{"weekday": 5, "opens_at": "09:00:00", "closes_at": "13:00:00"}]


def test_business_hours_validation(client, admin):
    inverted = [{"weekday": 0, "opens_at": "18:00", "closes_at": "09:00"}]
    assert client.put("/business-hours", json={"days": inverted}, headers=admin).status_code == 422

    repeated = [
        {"weekday": 0, "opens_at": "09:00", "closes_at": "12:00"},
        {"weekday": 0, "opens_at": "13:00", "closes_at": "18:00"},
    ]
    assert client.put("/business-hours", json={"days": repeated}, headers=admin).status_code == 422
