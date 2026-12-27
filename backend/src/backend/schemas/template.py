import uuid

from backend.schemas.base import Schema
from backend.schemas.transaction import TransactionCategory, TransactionType


class TemplateRead(Schema):
    id: uuid.UUID
    name: str
    type: TransactionType
    category: TransactionCategory
    from_account_id: uuid.UUID | None
    to_account_id: uuid.UUID | None
    jar_id: uuid.UUID | None
    amount: int | None
    is_archived: bool


class TemplateCreate(Schema):
    name: str
    type: TransactionType
    category: TransactionCategory
    from_account_id: uuid.UUID | None = None
    to_account_id: uuid.UUID | None = None
    jar_id: uuid.UUID | None = None
    amount: int | None = None


class TemplateUpdate(Schema):
    name: str | None = None
    type: TransactionType | None = None
    category: TransactionCategory | None = None
    from_account_id: uuid.UUID | None = None
    to_account_id: uuid.UUID | None = None
    jar_id: uuid.UUID | None = None
    amount: int | None = None
