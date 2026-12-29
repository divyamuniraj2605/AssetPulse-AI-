import os

# Use the in-memory database and a throw-away storage folder for all tests.
os.environ["MONGO_URI"] = "mongomock://test"
os.environ["STORAGE_DIR"] = os.path.join(os.path.dirname(__file__), ".tmp_storage")
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("S3_BUCKET", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import auth_service  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _reset_lockouts():
    auth_service.reset_lockouts()


def _login(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin(client):
    return _login(client, "admin@assetpulse.local", "Admin@123")


@pytest.fixture(scope="session")
def manager(client):
    return _login(client, "manager@assetpulse.local", "Manager@123")


@pytest.fixture(scope="session")
def tech(client):
    return _login(client, "tech1@assetpulse.local", "Tech@1234")
