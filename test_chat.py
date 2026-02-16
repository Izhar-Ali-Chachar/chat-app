# test_chat.py
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from main import app, get_db
from database import Base

# ── In-memory SQLite for tests ────────────────────────────────────────────────
TEST_DATABASE_URL = "sqlite:///./test_chat.db"
engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
Base.metadata.create_all(bind=engine)

client = TestClient(app)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def registered_user():
    resp = client.post("/auth/register", json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "testpassword123",
    })
    assert resp.status_code == 200
    return resp.json()


@pytest.fixture(scope="module")
def auth_token(registered_user):
    resp = client.post("/auth/login", json={
        "username": "testuser",
        "password": "testpassword123",
    })
    assert resp.status_code == 200
    return resp.json()["access_token"]


@pytest.fixture(scope="module")
def auth_headers(auth_token):
    return {"Authorization": f"Bearer {auth_token}"}


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_register_duplicate(registered_user):
    resp = client.post("/auth/register", json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "other",
    })
    assert resp.status_code == 400


def test_login_wrong_password():
    resp = client.post("/auth/login", json={
        "username": "testuser",
        "password": "wrongpassword",
    })
    assert resp.status_code == 401


def test_get_me(auth_headers):
    resp = client.get("/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["username"] == "testuser"


def test_create_room(auth_headers):
    resp = client.post(
        "/rooms/",
        json={"name": "General", "description": "Main chat room"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "General"
    return data


def test_list_rooms(auth_headers):
    resp = client.get("/rooms/")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_get_messages(auth_headers):
    # Create a room first
    room_resp = client.post(
        "/rooms/",
        json={"name": "Test Room"},
        headers=auth_headers,
    )
    room_id = room_resp.json()["id"]

    resp = client.get(f"/rooms/{room_id}/messages")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}