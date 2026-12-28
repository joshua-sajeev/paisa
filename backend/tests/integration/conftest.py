import os
from unittest.mock import MagicMock

import pytest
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


@pytest.fixture(autouse=True)
def isolate_router_state(monkeypatch: pytest.MonkeyPatch):
    session_store._sessions.clear()
    rate_limiter._buckets.clear()
    monkeypatch.setattr("backend.middleware.auth.DEMO_MODE", False)
    monkeypatch.setattr("backend.main.DEMO_MODE", False)
    monkeypatch.setattr("backend.routers.auth.DEMO_MODE", False)
    yield
    session_store._sessions.clear()
    rate_limiter._buckets.clear()
    app.dependency_overrides.clear()


@pytest.fixture
def mock_session() -> MagicMock:
    return MagicMock()


@pytest.fixture
def authed_client(mock_session: MagicMock) -> TestClient:
    app.dependency_overrides[get_session] = lambda: mock_session
    session = session_store.create()
    client = TestClient(app)
    client.cookies.set("session_id", session.id)
    return client
