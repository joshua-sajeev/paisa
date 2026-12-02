from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend_python.db.session import get_session
from backend_python.schemas.account import AccountCreate, AccountRead, AccountUpdate
from backend_python.services.account import AccountService

account_router = APIRouter(
    prefix="/accounts",
    tags=["accounts"],
)


SessionDep = Annotated[Session, Depends(get_session)]


@account_router.post(
    "",
    response_model=AccountRead,
    status_code=status.HTTP_201_CREATED,
)
@account_router.post(
    "/",
    response_model=AccountRead,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def create_account(
    data: AccountCreate,
    session: SessionDep,
) -> AccountRead:
    service = AccountService(session)
    return service.create_account(data)


@account_router.get(
    "",
    response_model=list[AccountRead],
)
@account_router.get(
    "/",
    response_model=list[AccountRead],
    include_in_schema=False,
)
def list_accounts(
    session: SessionDep,
    include_archived: Annotated[bool, Query()] = False,
) -> list[AccountRead]:
    service = AccountService(session)
    return service.list_accounts(include_archived=include_archived)


@account_router.patch(
    "/{account_id}",
    response_model=AccountRead,
)
def update_account(
    account_id: UUID,
    data: AccountUpdate,
    session: SessionDep,
) -> AccountRead:
    service = AccountService(session)
    return service.update_account(account_id, data)


# TODO: implement after txn
# @account_router.delete(
#     "/{account_id}",
#     status_code=status.HTTP_204_NO_CONTENT,
# )
# def delete_account(
#     account_id: UUID,
#     session: SessionDep,
# ) -> None:
#     service = AccountService(session)
#     service.delete_account(account_id)


@account_router.post(
    "/{account_id}/primary",
    response_model=AccountRead,
)
def set_primary_account(
    account_id: UUID,
    session: SessionDep,
) -> AccountRead:
    service = AccountService(session)
    return service.set_primary_account(account_id)


@account_router.post(
    "/{account_id}/archive",
    response_model=AccountRead,
)
def archive_account(
    account_id: UUID,
    session: SessionDep,
) -> AccountRead:
    service = AccountService(session)
    return service.archive_account(account_id)


@account_router.post(
    "/{account_id}/unarchive",
    response_model=AccountRead,
)
def unarchive_account(
    account_id: UUID,
    session: SessionDep,
) -> AccountRead:
    service = AccountService(session)
    return service.unarchive_account(account_id)
