import uuid
from typing import Literal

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
    allocated: int
    used: int
    available: int


class JarCreate(Schema):
    name: str
    icon_key: str = "jar"
    allocation_type: AllocationType
    allocation_value: int = 0
    rollover: bool = True


class JarUpdate(Schema):
    name: str | None = None
    icon_key: str | None = None
    rollover: bool | None = None


class JarAllocationRuleItem(Schema):
    id: uuid.UUID
    allocation_type: AllocationType
    allocation_value: int


class JarAllocationsReplace(Schema):
    jars: list[JarAllocationRuleItem]
