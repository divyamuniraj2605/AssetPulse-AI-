def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_login_success_returns_token_and_role(client):
    r = client.post("/api/auth/login", json={"email": "manager@assetpulse.local", "password": "Manager@123"})
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["role"] == "manager" and "password_hash" not in body["user"]


def test_login_wrong_password(client):
    r = client.post("/api/auth/login", json={"email": "admin@assetpulse.local", "password": "wrong"})
    assert r.status_code == 401


def test_lockout_after_repeated_failures(client):
    for _ in range(5):
        client.post("/api/auth/login", json={"email": "tech2@assetpulse.local", "password": "bad"})
    r = client.post("/api/auth/login", json={"email": "tech2@assetpulse.local", "password": "Tech@1234"})
    assert r.status_code == 429


def test_protected_route_requires_token(client):
    assert client.get("/api/assets").status_code == 401
    assert client.get("/api/assets", headers={"Authorization": "Bearer not-a-token"}).status_code == 401


def test_register_creates_technician_only(client):
    r = client.post("/api/auth/register", json={"name": "New Person", "email": "new.person@example.com", "password": "Passw0rd!x"})
    assert r.status_code == 201 and r.json()["role"] == "technician"
    dup = client.post("/api/auth/register", json={"name": "New Person", "email": "new.person@example.com", "password": "Passw0rd!x"})
    assert dup.status_code == 409


def test_register_validation(client):
    r = client.post("/api/auth/register", json={"name": "A", "email": "bad", "password": "short"})
    assert r.status_code == 422


def test_role_based_access_users_admin_only(client, admin, manager, tech):
    assert client.get("/api/users", headers=admin).status_code == 200
    assert client.get("/api/users", headers=manager).status_code == 403
    assert client.get("/api/users", headers=tech).status_code == 403


def test_admin_cannot_demote_self(client, admin):
    me = client.get("/api/auth/me", headers=admin).json()
    r = client.put(f"/api/users/{me['user_id']}", headers=admin, json={"role": "technician"})
    assert r.status_code == 400
