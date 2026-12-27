import uuid

from pydantic import Field

from backend.schemas.base import Schema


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
    name: str | None = Field(default=None, min_length=1, max_length=100)
    icon_key: str | None = Field(default=None, min_length=1, max_length=50)
