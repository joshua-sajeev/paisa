import uuid
from typing import Literal

from pydantic import Field

from backend_python.schemas.base import Schema

AllocationType = Literal["percentage", "remainder"]


class JarRead(Schema):
    id: uuid.UUID
    name: str
    icon_key: str
    allocation_type: AllocationType
    allocation_value: int
    is_archived: bool
    rollover: bool


class JarSummaryRead(JarRead):
    carry_in: int
    allocated_amount: int
    used_amount: int
    available_amount: int
    used_percentage: float
    available_percentage: float


class JarDetailsRead(Schema):
    id: uuid.UUID
    name: str
    icon_key: str
    allocation_type: AllocationType
    allocation_value: int
    carry_in: int
    allocated: int
    used: int
    available: int
    used_percentage: float
    available_percentage: float


class JarCreate(Schema):
    name: str = Field(max_length=100)
    icon_key: str = Field(default="jar", min_length=1, max_length=50)
    allocation_value: int | None = Field(default=None, ge=1, le=99)
    rollover: bool = True


class JarUpdate(Schema):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    icon_key: str | None = Field(default=None, min_length=1, max_length=50)
    rollover: bool | None = None
    is_archived: bool | None = None


class JarAllocationRuleItem(Schema):
    id: uuid.UUID
    allocation_type: str
    allocation_value: int


class JarAllocationsReplace(Schema):
    allocations: list[JarAllocationRuleItem]


class JarSetRemainder(Schema):
    allocation_value: int = Field(ge=1, le=99)
