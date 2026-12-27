from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from backend.core.config import SESSION_TTL_MINUTES
from backend.core.security import generate_session_token


@dataclass
class Session:
    id: str
    expires_at: datetime


class SessionStore(Protocol):
    def create(self) -> Session: ...

    def get(self, session_id: str) -> Session | None: ...

    def delete(self, session_id: str) -> None: ...


class InMemorySessionStore:
    def __init__(self, ttl_minutes: int = SESSION_TTL_MINUTES) -> None:
        self._ttl = timedelta(minutes=ttl_minutes)
        self._sessions: dict[str, Session] = {}

    def create(self) -> Session:
        now = datetime.now(UTC)
        expired = [k for k, s in self._sessions.items() if now >= s.expires_at]
        for k in expired:
            del self._sessions[k]
        session = Session(
            id=generate_session_token(),
            expires_at=now + self._ttl,
        )
        self._sessions[session.id] = session
        return session

    def get(self, session_id: str) -> Session | None:
        session = self._sessions.get(session_id)
        if session is None:
            return None
        if datetime.now(UTC) >= session.expires_at:
            self._sessions.pop(session_id, None)
            return None
        return session

    def delete(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)
