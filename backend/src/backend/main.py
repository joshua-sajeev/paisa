import asyncio
import logging
import os
import urllib.request
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text

from backend.core.config import DEMO_MODE
from backend.db.session import engine
from backend.errors.accounts import (
    AccountError,
    AccountHasTransactionsError,
    AccountNameEmptyError,
    AccountNotFoundError,
    ArchivedAccountCannotBePrimaryError,
    CannotDeletePrimaryAccountError,
    DuplicateAccountNameError,
    InvalidAccountUpdateError,
    PrimaryAccountAlreadyExistsError,
)
from backend.errors.auth import (
    AuthError,
    AuthRequiredError,
    InvalidPinError,
    InvalidSessionError,
    RateLimitExceededError,
)
from backend.errors.jars import (
    DuplicateJarNameError,
    EmptyAllocationConfigurationError,
    InvalidAllocationTypeError,
    InvalidAllocationValueError,
    InvalidDateRangeError,
    InvalidJarUpdateError,
    InvalidMonthError,
    JarError,
    JarHasRemainingBalanceError,
    JarNameEmptyError,
    JarNotFoundError,
    MissingRemainderJarError,
    MultipleRemainderJarsError,
    PercentageAllocationExceededError,
)
from backend.errors.transactions import (
    InsufficientBalanceError,
    StatementAccountNotFoundError,
    TransactionError,
    TransactionNotFoundError,
)
from backend.middleware.auth import require_auth
from backend.routers.account import account_router
from backend.routers.auth import auth_router
from backend.routers.dashboard import dashboard_router
from backend.routers.demo import demo_router
from backend.routers.jar import allocation_router, jar_router
from backend.routers.template import template_router
from backend.routers.transaction import statement_router, transaction_router
from backend.services.demo_seed import is_demo_stale, reset_and_seed_demo_data

logger = logging.getLogger(__name__)
if DEMO_MODE:
    logger.warning("Running in DEMO_MODE: authentication is disabled")


async def _keep_alive_loop(url: str, interval_seconds: int = 720) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await asyncio.to_thread(urllib.request.urlopen, url, timeout=10)
        except OSError as exc:
            logger.debug("Keep-alive ping failed: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if DEMO_MODE:
        with engine.begin() as conn:
            if is_demo_stale(conn):
                logger.info("Demo data stale or empty; resetting and seeding.")
                reset_and_seed_demo_data(conn)

    keep_alive_task: asyncio.Task[None] | None = None
    external_url = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
    keep_alive_enabled = os.getenv("KEEP_ALIVE_ENABLED", "false").lower() == "true"
    if external_url or keep_alive_enabled:
        port = os.getenv("PORT", "8000")
        target = (
            f"{external_url}/health"
            if external_url
            else f"http://127.0.0.1:{port}/health"
        )
        keep_alive_task = asyncio.create_task(_keep_alive_loop(target))

    try:
        yield
    finally:
        if keep_alive_task is not None:
            keep_alive_task.cancel()


app = FastAPI(title="Paisa API", lifespan=lifespan)
app.include_router(auth_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/auth")
app.include_router(demo_router, prefix="/api/v1")
app.include_router(
    account_router,
    prefix="/api/v1",
    dependencies=[Depends(require_auth)],
)
app.include_router(
    jar_router,
    prefix="/api/v1",
    dependencies=[Depends(require_auth)],
)
app.include_router(
    allocation_router,
    prefix="/api/v1",
    dependencies=[Depends(require_auth)],
)
app.include_router(
    transaction_router,
    prefix="/api/v1",
    dependencies=[Depends(require_auth)],
)
app.include_router(
    statement_router,
    prefix="/api/v1",
    dependencies=[Depends(require_auth)],
)
app.include_router(
    dashboard_router,
    prefix="/api/v1",
    dependencies=[Depends(require_auth)],
)
app.include_router(
    template_router,
    prefix="/api/v1",
    dependencies=[Depends(require_auth)],
)


@app.get("/health")
def health() -> dict[str, str]:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.exception_handler(AuthError)
async def auth_error_handler(
    _request: Request,
    exc: AuthError,
) -> JSONResponse:
    if isinstance(exc, AuthRequiredError):
        status_code, error, code, message = (
            401,
            "UNAUTHORIZED",
            "ERR_AUTH_REQUIRED",
            "Authentication required",
        )
    elif isinstance(exc, InvalidSessionError):
        status_code, error, code, message = (
            401,
            "UNAUTHORIZED",
            "ERR_INVALID_SESSION",
            "Invalid or expired session",
        )
    elif isinstance(exc, InvalidPinError):
        status_code, error, code, message = (
            401,
            "UNAUTHORIZED",
            "ERR_INVALID_CREDENTIALS",
            "Invalid credentials",
        )
    elif isinstance(exc, RateLimitExceededError):
        status_code, error, code, message = (
            429,
            "RATE_LIMITED",
            "ERR_RATE_LIMITED",
            "Too many requests",
        )
    else:
        status_code, error, code, message = (
            401,
            "UNAUTHORIZED",
            "ERR_AUTH_REQUIRED",
            "Authentication failed",
        )

    return JSONResponse(
        status_code=status_code,
        content={"error": error, "message": message, "code": code},
    )


@app.exception_handler(AccountError)
async def account_error_handler(
    _request: Request,
    exc: AccountError,
) -> JSONResponse:
    if isinstance(exc, AccountNotFoundError):
        status_code, error, code = 404, "NOT_FOUND", "ERR_ACCOUNT_NOT_FOUND"
        message = "Account not found"
    elif isinstance(exc, DuplicateAccountNameError):
        status_code, error, code = 409, "CONFLICT", "ERR_ACCOUNT_EXISTS"
        message = "Account name already exists"
    elif isinstance(exc, PrimaryAccountAlreadyExistsError):
        status_code, error, code = 409, "CONFLICT", "ERR_PRIMARY_EXISTS"
        message = "Primary account already exists"
    elif isinstance(exc, AccountNameEmptyError):
        status_code, error, code = 400, "VALIDATION_ERROR", "ERR_INVALID_NAME"
        message = "Invalid account name"
    elif isinstance(exc, InvalidAccountUpdateError):
        code = (
            "ERR_NO_FIELDS"
            if str(exc) == "At least one field must be provided"
            else "ERR_INVALID_INPUT"
        )
        status_code, error = 400, "VALIDATION_ERROR"
        message = str(exc)
    elif isinstance(exc, ArchivedAccountCannotBePrimaryError):
        status_code, error, code = 400, "VALIDATION_ERROR", "ERR_INVALID_INPUT"
        message = str(exc)
    elif isinstance(exc, CannotDeletePrimaryAccountError):
        status_code, error, code = 400, "VALIDATION_ERROR", "ERR_INVALID_INPUT"
        message = "Cannot archive the primary account"
    elif isinstance(exc, AccountHasTransactionsError):
        status_code, error, code = 409, "CONFLICT", "ERR_ACCOUNT_HAS_TRANSACTIONS"
        message = str(exc)
    else:
        logger.exception("unhandled account error", exc_info=exc)
        status_code, error, code = 500, "INTERNAL_ERROR", "ERR_INTERNAL_SERVER"
        message = "Internal server error"

    return JSONResponse(
        status_code=status_code,
        content={"error": error, "message": message, "code": code},
    )


@app.exception_handler(JarError)
async def jar_error_handler(
    _request: Request,
    exc: JarError,
) -> JSONResponse:
    if isinstance(exc, JarNotFoundError):
        status_code, error, code, message = (
            404,
            "NOT_FOUND",
            "ERR_JAR_NOT_FOUND",
            "Jar not found",
        )
    elif isinstance(exc, JarHasRemainingBalanceError):
        status_code, error, code, message = (
            409,
            "CONFLICT",
            "ERR_JAR_HAS_BALANCE",
            str(exc),
        )
    elif isinstance(exc, DuplicateJarNameError):
        status_code, error, code, message = (
            409,
            "CONFLICT",
            "ERR_JAR_EXISTS",
            "Jar name already exists",
        )
    elif isinstance(exc, JarNameEmptyError):
        status_code, error, code, message = (
            400,
            "VALIDATION_ERROR",
            "ERR_INVALID_NAME",
            "Invalid jar name",
        )
    elif isinstance(exc, InvalidAllocationTypeError):
        status_code, error, code, message = (
            400,
            "VALIDATION_ERROR",
            "ERR_INVALID_ALLOCATION_TYPE",
            "Invalid allocation type",
        )
    elif isinstance(exc, InvalidAllocationValueError):
        status_code, error, code, message = (
            400,
            "VALIDATION_ERROR",
            "ERR_INVALID_ALLOCATION_VALUE",
            "Invalid allocation value",
        )
    elif isinstance(
        exc,
        (
            EmptyAllocationConfigurationError,
            MissingRemainderJarError,
            MultipleRemainderJarsError,
            PercentageAllocationExceededError,
        ),
    ):
        status_code, error, code, message = (
            400,
            "VALIDATION_ERROR",
            "ERR_INVALID_ALLOCATION",
            str(exc) or "Invalid allocation configuration",
        )
    elif isinstance(exc, InvalidMonthError):
        status_code, error, code, message = (
            400,
            "VALIDATION_ERROR",
            "ERR_INVALID_MONTH",
            str(exc),
        )
    elif isinstance(exc, InvalidDateRangeError):
        status_code, error, code, message = (
            400,
            "VALIDATION_ERROR",
            "ERR_INVALID_DATE_RANGE",
            str(exc),
        )
    elif isinstance(exc, InvalidJarUpdateError):
        status_code, error, code, message = (
            400,
            "VALIDATION_ERROR",
            "ERR_INVALID_INPUT",
            str(exc) or "Invalid jar update",
        )
    else:
        logger.exception("unhandled jar error", exc_info=exc)
        status_code, error, code, message = (
            500,
            "INTERNAL_ERROR",
            "ERR_INTERNAL_SERVER",
            "Internal server error",
        )

    return JSONResponse(
        status_code=status_code,
        content={"error": error, "message": message, "code": code},
    )


@app.exception_handler(TransactionError)
async def transaction_error_handler(
    _request: Request,
    exc: TransactionError,
) -> JSONResponse:
    if isinstance(exc, TransactionNotFoundError):
        status_code, error, code = 404, "NOT_FOUND", "ERR_TRANSACTION_NOT_FOUND"
    elif isinstance(exc, StatementAccountNotFoundError):
        status_code, error, code = 404, "NOT_FOUND", "ERR_ACCOUNT_NOT_FOUND"
    elif isinstance(exc, InsufficientBalanceError):
        status_code, error, code = 400, "VALIDATION_ERROR", "ERR_INSUFFICIENT_BALANCE"
    else:
        status_code, error, code = 400, "VALIDATION_ERROR", "ERR_INVALID_TRANSACTION"
    return JSONResponse(
        status_code=status_code,
        content={"error": error, "message": str(exc), "code": code},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    errors = exc.errors()
    invalid_json = any(error["type"] == "json_invalid" for error in errors)
    invalid_id = any(
        error["loc"][:2]
        in {
            ("path", "account_id"),
            ("path", "jar_id"),
            ("path", "transaction_id"),
        }
        for error in errors
    )

    if invalid_json:
        body = {
            "error": "INVALID_REQUEST",
            "message": "Request body is invalid or too large",
            "code": "ERR_BAD_REQUEST",
        }
    elif invalid_id:
        is_jar_id = any(error["loc"][:2] == ("path", "jar_id") for error in errors)
        is_transaction_id = any(
            error["loc"][:2] == ("path", "transaction_id") for error in errors
        )
        body = {
            "error": "INVALID_REQUEST",
            "message": (
                "Invalid jar ID format"
                if is_jar_id
                else "Invalid transaction ID format"
                if is_transaction_id
                else "Invalid account ID format"
            ),
            "code": "ERR_INVALID_ID",
        }
    else:
        body = {
            "error": "VALIDATION_ERROR",
            "message": "Invalid request inputs",
            "code": "ERR_INVALID_INPUT",
        }

    return JSONResponse(status_code=422, content=body)


@app.exception_handler(HTTPException)
async def http_error_handler(
    _request: Request,
    exc: HTTPException,
) -> JSONResponse:
    if isinstance(exc.detail, dict):
        content = exc.detail
    else:
        content = {
            "error": "HTTP_ERROR",
            "message": str(exc.detail),
            "code": "ERR_HTTP_ERROR",
        }
    return JSONResponse(status_code=exc.status_code, content=content)


@app.exception_handler(Exception)
async def internal_error_handler(
    _request: Request,
    exc: Exception,
) -> JSONResponse:
    logger.exception("unhandled request error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={
            "error": "INTERNAL_ERROR",
            "message": "Internal server error",
            "code": "ERR_INTERNAL_SERVER",
        },
    )


_default_frontend_dir = Path(__file__).resolve().parents[3] / "frontend" / "out"
_frontend_dir = Path(os.getenv("FRONTEND_DIST_DIR", str(_default_frontend_dir)))
if _frontend_dir.is_dir():
    _frontend_root = _frontend_dir.resolve()

    @app.api_route(
        "/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False
    )
    def serve_frontend(full_path: str):
        clean_path = full_path.strip("/")
        if clean_path:
            for candidate in (
                _frontend_root / f"{clean_path}.html",
                _frontend_root / clean_path,
                _frontend_root / clean_path / "index.html",
            ):
                resolved = candidate.resolve()
                if not resolved.is_relative_to(_frontend_root):
                    raise HTTPException(status_code=404, detail="Not found")
                if resolved.is_file():
                    return FileResponse(resolved)
        return FileResponse(_frontend_root / "index.html")


def main() -> None:
    uvicorn.run(
        "backend.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        workers=1,
    )
