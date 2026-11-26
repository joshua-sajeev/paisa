import uuid
from backend_python.schemas.base import Schema

class Account(Schema):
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
    is_primary: bool | None = None
    is_archived: bool | None = None

class DashboardAccount(Schema):
    id: uuid.UUID
    name: str
    icon_key: str
    balance: int
    is_primary: bool

class AccountSummary(Schema):
    total_balance: int
    accounts: list[DashboardAccount]

