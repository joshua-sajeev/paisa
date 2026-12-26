import uuid
from datetime import datetime

from backend_python.schemas.base import Schema
from backend_python.schemas.jar import AllocationType


class JarAllocationRead(Schema):
    id: uuid.UUID
    transaction_id: uuid.UUID
    jar_id: uuid.UUID
    allocation_type: AllocationType
    amount: int
    created_at: datetime


class JarAllocationHistoryItem(JarAllocationRead):
    transaction_name: str
    occurred_at: datetime
    jar_name: str


class AllocationMonthlySummaryRead(Schema):
    month: str
    total_allocated: int
    jar_total_allocated: int | None = None


class AllocationHistoryRead(Schema):
    allocations: list[JarAllocationHistoryItem]
    total: int
    limit: int
    offset: int
    monthly_summary: AllocationMonthlySummaryRead
