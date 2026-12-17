from conftest import auth_header


def test_register_login_and_me(client):
    response = client.post(
        "/auth/register", json={"name": "Maria", "email": "Maria@Exemplo.com", "password": "senha-forte-1"}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "maria@exemplo.com"  # e-mail normalizado
    assert body["role"] == "client"
    assert "password" not in body and "password_hash" not in body

    headers = auth_header(client, "MARIA@exemplo.com", "senha-forte-1")
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["name"] == "Maria"


def test_duplicate_email_is_rejected(client, maria):
    response = client.post(
        "/auth/register", json={"name": "Outra", "email": "maria@exemplo.com", "password": "outra-senha-1"}
    )
    assert response.status_code == 409


def test_short_password_is_rejected(client):
    response = client.post("/auth/register", json={"name": "Ana", "email": "ana@exemplo.com", "password": "123"})
    assert response.status_code == 422


def test_wrong_password_and_unknown_email_get_same_error(client, maria):
    wrong = client.post("/auth/login", data={"username": "maria@exemplo.com", "password": "errada-123"})
    unknown = client.post("/auth/login", data={"username": "ninguem@exemplo.com", "password": "errada-123"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_protected_route_requires_valid_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer token-falso"}).status_code == 401


def test_client_cannot_use_admin_routes(client, maria):
    response = client.post("/services", json={"name": "Corte", "duration_minutes": 30, "price_cents": 0}, headers=maria)
    assert response.status_code == 403
