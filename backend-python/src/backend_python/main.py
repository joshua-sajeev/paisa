import logging
import os

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend_python.errors.accounts import (
    AccountError,
    AccountNameEmptyError,
    AccountNotFoundError,
    ArchivedAccountCannotBePrimaryError,
    CannotDeletePrimaryAccountError,
    DuplicateAccountNameError,
    InvalidAccountUpdateError,
    PrimaryAccountAlreadyExistsError,
)
from backend_python.routers.account import account_router

logger = logging.getLogger(__name__)
app = FastAPI(title="Paisa API")
app.include_router(account_router, prefix="/api/v1")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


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
    else:
        logger.exception("unhandled account error", exc_info=exc)
        status_code, error, code = 500, "INTERNAL_ERROR", "ERR_INTERNAL_SERVER"
        message = "Internal server error"

    return JSONResponse(
        status_code=status_code,
        content={"error": error, "message": message, "code": code},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    errors = exc.errors()
    invalid_json = any(error["type"] == "json_invalid" for error in errors)
    invalid_id = any(
        error["loc"][:2] == ("path", "account_id")
        for error in errors
    )

    if invalid_json:
        body = {
            "error": "INVALID_REQUEST",
            "message": "Request body is invalid or too large",
            "code": "ERR_BAD_REQUEST",
        }
    elif invalid_id:
        body = {
            "error": "INVALID_REQUEST",
            "message": "Invalid account ID format",
            "code": "ERR_INVALID_ID",
        }
    else:
        body = {
            "error": "VALIDATION_ERROR",
            "message": "Invalid request inputs",
            "code": "ERR_INVALID_INPUT",
        }

    return JSONResponse(status_code=400, content=body)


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


def main() -> None:
    uvicorn.run(
        "backend_python.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
    )
