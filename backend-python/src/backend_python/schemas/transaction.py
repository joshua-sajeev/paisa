import uuid
from datetime import datetime
from typing import Literal

from backend_python.schemas.base import Schema

TransactionType = Literal["income", "expense", "transfer"]
TransactionCategory = Literal[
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
]


class TransactionRead(Schema):
    id: uuid.UUID
    name: str
    type: TransactionType
    category: TransactionCategory
    from_account_id: uuid.UUID | None
    to_account_id: uuid.UUID | None
    jar_id: uuid.UUID | None
    amount: int
    occurred_at: datetime
    is_master_income: bool


class TransactionCreate(Schema):
    name: str
    type: TransactionType
    category: TransactionCategory
    from_account_id: uuid.UUID | None = None
    to_account_id: uuid.UUID | None = None
    jar_id: uuid.UUID | None = None
    amount: int
    occurred_at: datetime
    is_master_income: bool = False


class TransactionUpdate(Schema):
    name: str | None = None
    type: TransactionType | None = None
    category: TransactionCategory | None = None
    from_account_id: uuid.UUID | None = None
    to_account_id: uuid.UUID | None = None
    jar_id: uuid.UUID | None = None
    amount: int | None = None
    occurred_at: datetime | None = None
    is_master_income: bool | None = None
