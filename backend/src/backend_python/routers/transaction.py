from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from backend_python.db.session import get_session
from backend_python.schemas.transaction import (
    AccountStatementRead,
    TransactionCreate,
    TransactionListRead,
    TransactionRead,
    TransactionUpdate,
)
from backend_python.services.statement import StatementService
from backend_python.services.transaction import TransactionService

transaction_router = APIRouter(prefix="/transactions", tags=["transactions"])
statement_router = APIRouter(tags=["statements"])
SessionDep = Annotated[Session, Depends(get_session)]
IST = ZoneInfo("Asia/Kolkata")
CATEGORIES = {
    "food",
    "transport",
    "entertainment",
    "groceries",
    "health",
    "transfer",
    "donation",
    "investment",
    "housing",
    "other",
}
TRANSACTION_TYPES = {"income", "expense", "transfer"}


def _parse_time(value: str, *, upper_bound: bool = False) -> datetime | None:
    try:
        parsed_date = date.fromisoformat(value)
        if parsed_date.isoformat() == value:
            if upper_bound:
                parsed_date += timedelta(days=1)
            return datetime.combine(parsed_date, time.min, IST).astimezone(UTC)
    except ValueError:
        pass
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(UTC)


def _optional_uuid(value: str | None) -> UUID | None:
    if not value:
        return None
    try:
        return UUID(value)
    except ValueError:
        return None


def _optional_int(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _global_filters(request: Request) -> dict[str, object]:
    query = request.query_params
    try:
        limit = int(query.get("limit", "20"))
        if limit <= 0:
            limit = 20
        limit = min(limit, 100)
    except ValueError:
        limit = 20
    try:
        offset = max(0, int(query.get("offset", "0")))
    except ValueError:
        offset = 0
    txn_type = query.get("type")
    category = query.get("category")
    start = query.get("from_date")
    end = query.get("to_date")
    return {
        "limit": limit,
        "offset": offset,
        "search": query.get("search") or None,
        "account_id": _optional_uuid(query.get("account_id") or query.get("account")),
        "jar_id": _optional_uuid(query.get("jar_id")),
        "transaction_type": txn_type if txn_type in TRANSACTION_TYPES else None,
        "category": category if category in CATEGORIES else None,
        "from_date": _parse_time(start) if start else None,
        "to_date": _parse_time(end, upper_bound=True) if end else None,
        "min_amount": _optional_int(query.get("min_amount")),
        "max_amount": _optional_int(query.get("max_amount")),
    }


def _bad_filter(code: str, message: str) -> None:
    raise HTTPException(
        status_code=400,
        detail={"error": "BAD_REQUEST", "message": message, "code": code},
    )


def _statement_filters(request: Request) -> dict[str, object]:
    query = request.query_params
    try:
        limit = int(query.get("limit", "20"))
    except ValueError:
        _bad_filter("INVALID_LIMIT", "limit must be between 1 and 100")
    if not 1 <= limit <= 100:
        _bad_filter("INVALID_LIMIT", "limit must be between 1 and 100")
    cursor = _optional_uuid(query.get("cursor"))
    if query.get("cursor") and cursor is None:
        _bad_filter("INVALID_CURSOR", "cursor must be a transaction UUID")

    txn_type = query.get("type") or None
    if txn_type is not None and txn_type not in TRANSACTION_TYPES:
        _bad_filter("INVALID_TYPE", "type must be income, expense or transfer")
    category = query.get("category") or None
    if category is not None and category not in CATEGORIES:
        _bad_filter("INVALID_CATEGORY", "unknown category")
    jar_id = _optional_uuid(query.get("jar_id"))
    if query.get("jar_id") and jar_id is None:
        _bad_filter("INVALID_JAR_ID", "jar_id must be a UUID")

    amounts: dict[str, int | None] = {}
    for key in ("min_amount", "max_amount"):
        value = query.get(key)
        if value is None:
            amounts[key] = None
            continue
        try:
            parsed = int(value)
        except ValueError:
            _bad_filter(
                "INVALID_MIN_AMOUNT" if key == "min_amount" else "INVALID_MAX_AMOUNT",
                f"{key} must be a non-negative integer in paise",
            )
        if parsed < 0:
            _bad_filter(
                "INVALID_MIN_AMOUNT" if key == "min_amount" else "INVALID_MAX_AMOUNT",
                f"{key} must be a non-negative integer in paise",
            )
        amounts[key] = parsed

    dates: dict[str, datetime | None] = {}
    for key, upper in (("from_date", False), ("to_date", True)):
        value = query.get(key)
        parsed = _parse_time(value, upper_bound=upper) if value else None
        if value and parsed is None:
            _bad_filter(
                "INVALID_FROM_DATE" if key == "from_date" else "INVALID_TO_DATE",
                f"{key} must be YYYY-MM-DD or RFC 3339",
            )
        dates[key] = parsed
    if (
        dates["from_date"] is not None
        and dates["to_date"] is not None
        and dates["from_date"] >= dates["to_date"]
    ):
        _bad_filter("INVALID_DATE_RANGE", "from_date must not be after to_date")

    return {
        "limit": limit,
        "cursor": cursor,
        "search": query.get("search") or None,
        "transaction_type": txn_type,
        "category": category,
        "jar_name": query.get("jar_name") or None,
        "jar_id": jar_id,
        "from_date": dates["from_date"],
        "to_date": dates["to_date"],
        **amounts,
    }


@transaction_router.post("", response_model=TransactionRead, status_code=201)
@transaction_router.post(
    "/", response_model=TransactionRead, status_code=201, include_in_schema=False
)
def create_transaction(data: TransactionCreate, session: SessionDep) -> TransactionRead:
    return TransactionService(session).create(data)


@transaction_router.get("", response_model=TransactionListRead)
@transaction_router.get(
    "/", response_model=TransactionListRead, include_in_schema=False
)
def list_transactions(request: Request, session: SessionDep) -> TransactionListRead:
    return TransactionService(session).list(**_global_filters(request))


@transaction_router.get("/{transaction_id}", response_model=TransactionRead)
def get_transaction(transaction_id: UUID, session: SessionDep) -> TransactionRead:
    return TransactionService(session).get(transaction_id)


@transaction_router.patch("/{transaction_id}", response_model=TransactionRead)
def update_transaction(
    transaction_id: UUID,
    data: TransactionUpdate,
    session: SessionDep,
) -> TransactionRead:
    return TransactionService(session).update(transaction_id, data)


@transaction_router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(transaction_id: UUID, session: SessionDep) -> Response:
    TransactionService(session).delete(transaction_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@statement_router.get(
    "/accounts/{account_id}/statement", response_model=AccountStatementRead
)
def get_account_statement(
    account_id: UUID,
    request: Request,
    session: SessionDep,
) -> AccountStatementRead:
    filters = _statement_filters(request)
    try:
        return StatementService(session).get(account_id, **filters)
    except ValueError as exc:
        _bad_filter("INVALID_CURSOR", str(exc))
