import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.main import serve_frontend
from backend.middleware import rate_limiter


def _fake_request(host: str = "10.0.0.1", headers: dict[str, str] | None = None):
    return SimpleNamespace(
        client=SimpleNamespace(host=host),
        headers=headers or {},
    )


def test_get_client_ip_ignores_spoofed_forwarded_for(monkeypatch):
    monkeypatch.setattr(rate_limiter, "TRUST_PROXY_HEADERS", False)
    req = _fake_request(host="10.0.0.1", headers={"X-Forwarded-For": "1.2.3.4"})
    assert rate_limiter.get_client_ip(req) == "10.0.0.1"


def test_get_client_ip_uses_forwarded_for_when_trusted(monkeypatch):
    monkeypatch.setattr(rate_limiter, "TRUST_PROXY_HEADERS", True)
    req = _fake_request(
        host="10.0.0.1", headers={"X-Forwarded-For": "1.2.3.4, 5.6.7.8"}
    )
    assert rate_limiter.get_client_ip(req) == "1.2.3.4"


def test_rate_limiter_prunes_stale_buckets():
    limiter = rate_limiter.LoginRateLimiter(rate_per_minute=5, burst=5)
    asyncio.run(limiter.check("old-ip"))
    limiter._buckets["old-ip"].last_refill -= 1000.0
    asyncio.run(limiter.check("new-ip"))
    assert "old-ip" not in limiter._buckets
    assert "new-ip" in limiter._buckets


def test_serve_frontend_blocks_path_traversal():
    with pytest.raises(HTTPException) as exc_info:
        serve_frontend("../../.env")
    assert exc_info.value.status_code == 404


def test_session_store_purges_expired_on_create():
    from datetime import timedelta

    from backend.db.session_store import InMemorySessionStore

    store = InMemorySessionStore(ttl_minutes=5)
    old = store.create()
    old.expires_at -= timedelta(minutes=10)
    new = store.create()
    assert old.id not in store._sessions
    assert new.id in store._sessions
