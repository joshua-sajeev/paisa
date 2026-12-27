import uuid
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import (
    AwareDatetime,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from backend.schemas.base import Schema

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
IST = ZoneInfo("Asia/Kolkata")


class TransactionRead(Schema):
    id: uuid.UUID
    name: str
    type: TransactionType
    category: TransactionCategory
    from_account_id: uuid.UUID | None
    to_account_id: uuid.UUID | None
    jar_id: uuid.UUID | None
    amount: int
    occurred_at: AwareDatetime
    is_master_income: bool
    created_at: datetime
    updated_at: datetime
    balance_after: int | None = None

    @field_serializer("occurred_at")
    def serialize_occurred_at(self, value: datetime) -> datetime:
        return value.astimezone(IST)


class TransactionListItemRead(Schema):
    id: uuid.UUID
    name: str
    occurred_at: datetime
    type: TransactionType
    amount: int
    jar_name: str | None
    account: str
    account_balance: int | None
    category: TransactionCategory


class TransactionListRead(Schema):
    transactions: list[TransactionListItemRead]
    total: int


class StatementAccountRead(Schema):
    id: uuid.UUID
    name: str
    icon_key: str
    balance: int
    is_primary: bool
    is_archived: bool


class StatementSummaryRead(Schema):
    inflow: int
    outflow: int
    net: int


class StatementTransactionRead(Schema):
    id: uuid.UUID
    name: str
    occurred_at: datetime
    type: TransactionType
    category: TransactionCategory
    jar_name: str | None
    account: str | None = None
    amount: int
    balance_after: int
    day_closing_balance: int

    @field_serializer("occurred_at")
    def serialize_occurred_at(self, value: datetime) -> datetime:
        return value.astimezone(IST)


class AccountStatementRead(Schema):
    account: StatementAccountRead
    transactions: list[StatementTransactionRead]
    total: int
    summary: StatementSummaryRead
    next_cursor: uuid.UUID | None


class TransactionCreate(Schema):
    name: str = Field(max_length=120)
    type: TransactionType
    category: TransactionCategory
    from_account_id: uuid.UUID | None = None
    to_account_id: uuid.UUID | None = None
    jar_id: uuid.UUID | None = None
    amount: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_accounts(self) -> "TransactionCreate":
        if self.from_account_id is None and self.to_account_id is None:
            raise ValueError("Either from_account_id or to_account_id must be provided")
        return self

    occurred_at: AwareDatetime | None = None
    is_master_income: bool = False

    @field_validator("from_account_id", "to_account_id", "jar_id", mode="before")
    @classmethod
    def empty_uuid_is_none(cls, value: object) -> object:
        return None if value == "" else value


class TransactionUpdate(Schema):
    name: str = Field(max_length=120)
    category: TransactionCategory
    from_account_id: uuid.UUID | None = None
    to_account_id: uuid.UUID | None = None
    jar_id: uuid.UUID | None = None
    amount: int
    occurred_at: AwareDatetime | None = None
    is_master_income: bool = False

    @field_validator("from_account_id", "to_account_id", "jar_id", mode="before")
    @classmethod
    def empty_uuid_is_none(cls, value: object) -> object:
        return None if value == "" else value
