import uuid

from backend_python.schemas.base import Schema


class AccountRead(Schema):
    id: uuid.UUID
    name: str
    icon_key: str
    balance: int
    is_primary: bool
    is_archived: bool


class AccountCreate(Schema):
    name: str
    icon_key: str = "bank"


class AccountUpdate(Schema):
    name: str | None = None
    icon_key: str | None = None
