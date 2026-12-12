import os
import shutil
import sys
import tempfile
import uuid
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Isolate pytest runs from local dev database, uploads, reports, and .env.local
_TEST_TMP_DIR = tempfile.mkdtemp(prefix="panoptes_pytest_")
os.environ["PANOPTES_ENV"] = "test"
os.environ["PANOPTES_SEED_DEMO_ACCOUNTS"] = "false"
os.environ["PANOPTES_DATA_DIR"] = _TEST_TMP_DIR
os.environ["PANOPTES_MODEL_DIR"] = os.path.join(BACKEND_DIR, "data", "models")
os.environ["PANOPTES_AUTH_SECRET"] = "pytest-isolated-signing-secret-0123456789"
_TEST_DB_PATH = os.path.join(_TEST_TMP_DIR, "test_inspections.db").replace("\\", "/")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH}"

from app.core.security import create_access_token, hash_password  # noqa: E402
from app.db.models import UserAccount  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_TEST_TMP_DIR, ignore_errors=True)


def make_citizen_headers(client: TestClient, username: str | None = None) -> dict[str, str]:
    uname = username or f"citizen_{uuid.uuid4().hex[:8]}"
    res = client.post(
        "/api/auth/register",
        json={
            "username": uname,
            "password": "TestPassword123!",
            "display_name": "Test Citizen",
            "state": "Maharashtra",
            "district": "Mumbai City",
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_inspector_headers(username: str | None = None) -> dict[str, str]:
    uname = username or f"inspector_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        user = UserAccount(
            username=uname,
            display_name="Test Inspector",
            password_hash=hash_password("InspectorPass123!"),
            role="INSPECTOR",
            state="Delhi",
            district="New Delhi",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_access_token(user)
        return {"Authorization": f"Bearer {token}"}
    finally:
        db.close()


@pytest.fixture
def citizen_auth():
    def _factory(client: TestClient, username: str | None = None):
        return make_citizen_headers(client, username)

    return _factory


@pytest.fixture
def inspector_auth():
    def _factory(username: str | None = None):
        return make_inspector_headers(username)

    return _factory
