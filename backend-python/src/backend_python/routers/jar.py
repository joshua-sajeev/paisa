from calendar import monthrange
from datetime import date, datetime, time, timedelta
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend_python.db.session import get_session
from backend_python.errors.jars import (
    InvalidAllocationTypeError,
    InvalidDateRangeError,
    InvalidJarUpdateError,
    InvalidMonthError,
)
from backend_python.schemas.jar import (
    JarAllocationsReplace,
    JarCreate,
    JarDetailsRead,
    JarRead,
    JarSetRemainder,
    JarSummaryRead,
    JarUpdate,
)
from backend_python.schemas.jar_allocation import AllocationHistoryRead
from backend_python.services.jar import JarService

jar_router = APIRouter(prefix="/jars", tags=["jars"])
allocation_router = APIRouter(prefix="/allocations", tags=["allocations"])
SessionDep = Annotated[Session, Depends(get_session)]
IST = ZoneInfo("Asia/Kolkata")


def _date(value: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise InvalidDateRangeError("Dates must use YYYY-MM-DD format") from exc
    if parsed.isoformat() != value:
        raise InvalidDateRangeError("Dates must use YYYY-MM-DD format")
    return parsed


def _range(
    start_date: str | None,
    end_date: str | None,
) -> tuple[datetime, datetime]:
    if (start_date is None) != (end_date is None):
        raise InvalidDateRangeError("start_date and end_date must be provided together")
    if start_date is None:
        now = datetime.now(IST)
        first = date(now.year, now.month, 1)
        last = date(now.year, now.month, monthrange(now.year, now.month)[1])
        start, end = first, last
    else:
        start, end = _date(start_date), _date(end_date or "")
    if end < start:
        raise InvalidDateRangeError("end_date must not be before start_date")
    if (end - start).days >= 366:
        raise InvalidDateRangeError("date range must not exceed 366 days")
    return (
        datetime.combine(start, time.min, IST),
        datetime.combine(end + timedelta(days=1), time.min, IST),
    )


def _month_range(value: str) -> tuple[datetime, datetime]:
    try:
        parsed = datetime.strptime(value, "%Y-%m")
    except ValueError as exc:
        raise InvalidMonthError("month must use YYYY-MM format") from exc
    if parsed.strftime("%Y-%m") != value:
        raise InvalidMonthError("month must use YYYY-MM format")
    first = date(parsed.year, parsed.month, 1)
    next_month = (
        date(parsed.year + 1, 1, 1)
        if parsed.month == 12
        else date(parsed.year, parsed.month + 1, 1)
    )
    return (
        datetime.combine(first, time.min, IST),
        datetime.combine(next_month, time.min, IST),
    )


@jar_router.post("", response_model=JarRead, status_code=status.HTTP_201_CREATED)
def create_jar(data: JarCreate, session: SessionDep) -> JarRead:
    return JarService(session).create_jar(data)


@jar_router.get("", response_model=list[JarSummaryRead])
def list_jars(
    session: SessionDep,
    start_date: Annotated[str | None, Query()] = None,
    end_date: Annotated[str | None, Query()] = None,
) -> list[JarSummaryRead]:
    start, end = _range(start_date, end_date)
    return JarService(session).list_jars(start, end)


@jar_router.get("/{jar_id}/details", response_model=JarDetailsRead)
def get_jar_details(jar_id: UUID, session: SessionDep) -> JarDetailsRead:
    start, end = _range(None, None)
    return JarService(session).get_details(jar_id, start, end)


@jar_router.patch("/allocations", status_code=status.HTTP_200_OK)
def update_allocations(
    data: JarAllocationsReplace,
    session: SessionDep,
) -> dict[str, str]:
    if not data.allocations:
        raise InvalidJarUpdateError("At least one allocation must be provided")
    JarService(session).update_allocations(data.allocations)
    return {"message": "Jar allocations updated successfully"}


@jar_router.patch("/{jar_id}")
def update_jar(
    jar_id: UUID,
    data: JarUpdate,
    session: SessionDep,
) -> dict[str, str]:
    JarService(session).update_jar(jar_id, data)
    return {"message": "Jar updated successfully"}


@jar_router.post("/{jar_id}/archive", response_model=JarRead)
def archive_jar(jar_id: UUID, session: SessionDep) -> JarRead:
    return JarService(session).update_jar(jar_id, JarUpdate(is_archived=True))


@jar_router.post("/{jar_id}/unarchive", response_model=JarRead)
def unarchive_jar(jar_id: UUID, session: SessionDep) -> JarRead:
    return JarService(session).update_jar(jar_id, JarUpdate(is_archived=False))


@jar_router.post("/{jar_id}/remainder", response_model=JarRead)
def set_remainder_jar(
    jar_id: UUID,
    session: SessionDep,
    data: JarSetRemainder | None = None,
) -> JarRead:
    allocation_value = data.allocation_value if data is not None else None
    return JarService(session).set_remainder_jar(jar_id, allocation_value)


@allocation_router.get(
    "",
    response_model=AllocationHistoryRead,
    response_model_exclude_none=True,
)
@allocation_router.get(
    "/",
    response_model=AllocationHistoryRead,
    response_model_exclude_none=True,
    include_in_schema=False,
)
def list_allocations(
    session: SessionDep,
    search: Annotated[str | None, Query()] = None,
    jar_id: Annotated[UUID | None, Query()] = None,
    allocation_type: Annotated[str | None, Query()] = None,
    from_date: Annotated[str | None, Query()] = None,
    to_date: Annotated[str | None, Query()] = None,
    min_amount: Annotated[int | None, Query(ge=0)] = None,
    max_amount: Annotated[int | None, Query(ge=0)] = None,
    month: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AllocationHistoryRead:
    if allocation_type not in (None, "percentage", "remainder"):
        raise InvalidAllocationTypeError()
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        raise InvalidDateRangeError("min_amount must not exceed max_amount")
    from_start = _date(from_date) if from_date is not None else None
    to_end = _date(to_date) if to_date is not None else None
    if from_start is not None and to_end is not None and to_end < from_start:
        raise InvalidDateRangeError("to_date must not be before from_date")

    now = datetime.now(IST)
    summary_month = month or now.strftime("%Y-%m")
    if (
        month is None
        and from_start is not None
        and to_end is not None
        and from_start.year == to_end.year
        and from_start.month == to_end.month
    ):
        summary_month = from_start.strftime("%Y-%m")
    month_start, month_end = _month_range(summary_month)
    return JarService(session).list_allocations(
        month=summary_month,
        month_start=month_start,
        month_end=month_end,
        search=search,
        jar_id=jar_id,
        allocation_type=allocation_type,
        from_date=(
            datetime.combine(from_start, time.min, IST)
            if from_start is not None
            else None
        ),
        to_date=(
            datetime.combine(to_end + timedelta(days=1), time.min, IST)
            if to_end is not None
            else None
        ),
        min_amount=min_amount,
        max_amount=max_amount,
        limit=limit,
        offset=offset,
    )
