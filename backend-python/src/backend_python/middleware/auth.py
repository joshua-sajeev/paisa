from fastapi import Request

from backend_python.core.config import DEMO_MODE
from backend_python.db.session_store import InMemorySessionStore, Session
from backend_python.errors.auth import AuthRequiredError, InvalidSessionError

session_store = InMemorySessionStore()


def require_auth(request: Request) -> Session | None:
    if DEMO_MODE:
        return None
    session_id = request.cookies.get("session_id")
    if not session_id:
        raise AuthRequiredError("Authentication required")
    session = session_store.get(session_id)
    if session is None:
        raise InvalidSessionError("Invalid or expired session")
    return session
