import os
from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient

os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "paisa_test")
os.environ.setdefault("DB_USER", "paisa")
os.environ.setdefault("DB_PASSWORD", "paisa")
os.environ.setdefault("APP_PIN_HASH", "dummy-hash")

from backend.db.session import get_session
from backend.main import app
from backend.middleware.auth import session_store
from backend.middleware.rate_limiter import rate_limiter

_TEST_PIN = "123456"
_TEST_PIN_HASH = PasswordHasher().hash(_TEST_PIN)


@pytest.fixture(autouse=True)
def isolate_auth_state(monkeypatch: pytest.MonkeyPatch):
    session_store._sessions.clear()
    rate_limiter._buckets.clear()
    monkeypatch.setattr("backend.core.security.APP_PIN_HASH", _TEST_PIN_HASH)
    monkeypatch.setattr("backend.routers.auth.DEMO_MODE", False)
    monkeypatch.setattr("backend.routers.auth.COOKIE_SECURE", False)
    monkeypatch.setattr("backend.middleware.auth.DEMO_MODE", False)
    monkeypatch.setattr("backend.main.DEMO_MODE", False)
    yield
    session_store._sessions.clear()
    rate_limiter._buckets.clear()
    app.dependency_overrides.clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_login_wrong_pin_returns_401_and_no_cookie(client: TestClient) -> None:
    response = client.post("/api/v1/login", json={"pin": "999999"})

    assert response.status_code == 401
    assert response.json() == {
        "error": "UNAUTHORIZED",
        "code": "ERR_INVALID_CREDENTIALS",
        "message": "Invalid credentials",
    }
    assert "session_id" not in response.cookies
    assert len(session_store._sessions) == 0


def test_login_valid_pin_creates_session_and_sets_httponly_cookie(
    client: TestClient,
) -> None:
    response = client.post("/api/v1/login", json={"pin": _TEST_PIN})

    assert response.status_code == 200
    assert response.json() == {"authenticated": True}
    assert "session_id" in response.cookies

    set_cookie = response.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie

    session_id = response.cookies["session_id"]
    assert session_store.get(session_id) is not None


def test_logout_deletes_session_and_clears_cookie(client: TestClient) -> None:
    login_resp = client.post("/api/v1/login", json={"pin": _TEST_PIN})
    session_id = login_resp.cookies["session_id"]
    assert session_store.get(session_id) is not None

    logout_resp = client.post("/api/v1/logout")

    assert logout_resp.status_code == 204
    assert session_store.get(session_id) is None
    set_cookie = logout_resp.headers.get("set-cookie", "").lower()
    assert "session_id=" in set_cookie
    assert "max-age=0" in set_cookie or "expires=" in set_cookie


def test_protected_route_missing_session_returns_401(client: TestClient) -> None:
    response = client.get("/api/v1/accounts")

    assert response.status_code == 401
    assert response.json() == {
        "error": "UNAUTHORIZED",
        "code": "ERR_AUTH_REQUIRED",
        "message": "Authentication required",
    }


def test_protected_route_invalid_session_returns_401(client: TestClient) -> None:
    client.cookies.set("session_id", "nonexistent-session-token")
    response = client.get("/api/v1/accounts")

    assert response.status_code == 401
    assert response.json() == {
        "error": "UNAUTHORIZED",
        "code": "ERR_INVALID_SESSION",
        "message": "Invalid or expired session",
    }


def test_protected_route_expired_session_returns_401(client: TestClient) -> None:
    session = session_store.create()
    session.expires_at -= timedelta(hours=1)
    client.cookies.set("session_id", session.id)

    response = client.get("/api/v1/accounts")

    assert response.status_code == 401
    assert response.json() == {
        "error": "UNAUTHORIZED",
        "code": "ERR_INVALID_SESSION",
        "message": "Invalid or expired session",
    }
    assert session.id not in session_store._sessions


def test_protected_route_valid_session_allows_access(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    mock_db = MagicMock()
    app.dependency_overrides[get_session] = lambda: mock_db
    monkeypatch.setattr(
        "backend.routers.account.list_accounts",
        lambda _db, include_archived=False: [],
    )

    login_resp = client.post("/api/v1/login", json={"pin": _TEST_PIN})
    assert login_resp.status_code == 200

    response = client.get("/api/v1/accounts")
    assert response.status_code == 200
    assert response.json() == []


def test_demo_mode_bypasses_pin_and_reports_authenticated(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("backend.routers.auth.DEMO_MODE", True)
    monkeypatch.setattr("backend.middleware.auth.DEMO_MODE", True)

    session_resp = client.get("/api/v1/session")
    assert session_resp.status_code == 200
    assert session_resp.json() == {"authenticated": True}

    login_resp = client.post("/api/v1/login", json={"pin": "000000"})
    assert login_resp.status_code == 200
    assert login_resp.json() == {"authenticated": True}

    mock_db = MagicMock()
    app.dependency_overrides[get_session] = lambda: mock_db
    monkeypatch.setattr(
        "backend.routers.account.list_accounts",
        lambda _db, include_archived=False: [],
    )
    protected_resp = client.get("/api/v1/accounts")
    assert protected_resp.status_code == 200
