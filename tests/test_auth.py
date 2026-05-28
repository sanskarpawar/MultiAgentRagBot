def test_login_success(client):
    response = client.post(
        "/auth/login",
        json={"username": "demo", "password": "demo"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]


def test_login_invalid_credentials(client):
    response = client.post(
        "/auth/login",
        json={"username": "demo", "password": "wrong"},
    )
    assert response.status_code == 401


def test_protected_route_requires_auth(client):
    response = client.get("/weather")
    assert response.status_code == 401
