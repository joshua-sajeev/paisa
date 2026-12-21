from typing import Literal, cast

from fastapi import APIRouter, Depends, Request, Response

from backend_python.core.config import (
    COOKIE_SAMESITE,
    COOKIE_SECURE,
    DEMO_MODE,
    SESSION_TTL_MINUTES,
)
from backend_python.core.security import verify_pin
from backend_python.middleware.auth import session_store
from backend_python.middleware.rate_limiter import require_login_rate_limit
from backend_python.schemas.auth import LoginRequest, SessionResponse

auth_router = APIRouter(tags=["auth"])


@auth_router.post(
    "/login",
    response_model=SessionResponse,
    dependencies=[Depends(require_login_rate_limit)],
)
def login(payload: LoginRequest, response: Response) -> SessionResponse:
    if not DEMO_MODE:
        verify_pin(payload.pin)
    session = session_store.create()
    response.set_cookie(
        key="session_id",
        value=session.id,
        httponly=True,
        secure=bool(COOKIE_SECURE),
        samesite=cast(Literal["lax", "strict", "none"], str(COOKIE_SAMESITE)),
        max_age=SESSION_TTL_MINUTES * 60,
    )
    return SessionResponse(authenticated=True)


@auth_router.post("/logout", status_code=204)
def logout(request: Request, response: Response) -> None:
    session_id = request.cookies.get("session_id")
    if session_id:
        session_store.delete(session_id)
    response.delete_cookie(key="session_id")


@auth_router.get("/session", response_model=SessionResponse)
def get_session(request: Request) -> SessionResponse:
    if DEMO_MODE:
        return SessionResponse(authenticated=True)
    session_id = request.cookies.get("session_id")
    authenticated = bool(session_id and session_store.get(session_id) is not None)
    return SessionResponse(authenticated=authenticated)
