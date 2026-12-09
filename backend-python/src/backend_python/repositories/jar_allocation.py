from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend_python.models.jar import Jar
from backend_python.models.jar_allocation import JarAllocation
from backend_python.models.transaction import Transaction


class JarAllocationRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, allocation: JarAllocation) -> None:
        self.db.add(allocation)
        self.db.flush()

    def delete_by_transaction_id(self, transaction_id: UUID) -> None:
        self.db.query(JarAllocation).filter(
            JarAllocation.transaction_id == transaction_id
        ).delete(synchronize_session=False)
        self.db.flush()

    def sum_allocated(
        self,
        jar_id: UUID,
        start: datetime | None,
        end: datetime | None,
    ) -> int:
        stmt = (
            select(func.coalesce(func.sum(JarAllocation.amount), 0))
            .join(Transaction, Transaction.id == JarAllocation.transaction_id)
            .where(JarAllocation.jar_id == jar_id)
        )
        if start is not None:
            stmt = stmt.where(Transaction.occurred_at >= start)
        if end is not None:
            stmt = stmt.where(Transaction.occurred_at < end)
        return int(self.db.scalar(stmt) or 0)

    def sum_used(
        self,
        jar_id: UUID,
        start: datetime | None,
        end: datetime | None,
    ) -> int:
        stmt = select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.jar_id == jar_id,
            Transaction.type == "expense",
        )
        if start is not None:
            stmt = stmt.where(Transaction.occurred_at >= start)
        if end is not None:
            stmt = stmt.where(Transaction.occurred_at < end)
        return int(self.db.scalar(stmt) or 0)

    def list_history(
        self,
        *,
        search: str | None,
        jar_id: UUID | None,
        allocation_type: str | None,
        from_date: datetime | None,
        to_date: datetime | None,
        min_amount: int | None,
        max_amount: int | None,
        limit: int,
        offset: int,
    ) -> tuple[list[tuple[JarAllocation, str, str, datetime, str]], int]:
        stmt = (
            select(
                JarAllocation,
                Transaction.name,
                Jar.name,
                Transaction.occurred_at,
                JarAllocation.allocation_type,
            )
            .join(Transaction, Transaction.id == JarAllocation.transaction_id)
            .join(Jar, Jar.id == JarAllocation.jar_id)
        )
        count_stmt = (
            select(func.count())
            .select_from(JarAllocation)
            .join(Transaction, Transaction.id == JarAllocation.transaction_id)
            .join(Jar, Jar.id == JarAllocation.jar_id)
        )
        conditions = []
        if search:
            conditions.append(Transaction.name.ilike(f"%{search}%"))
        if jar_id is not None:
            conditions.append(JarAllocation.jar_id == jar_id)
        if allocation_type is not None:
            conditions.append(JarAllocation.allocation_type == allocation_type)
        if from_date is not None:
            conditions.append(Transaction.occurred_at >= from_date)
        if to_date is not None:
            conditions.append(Transaction.occurred_at < to_date)
        if min_amount is not None:
            conditions.append(JarAllocation.amount >= min_amount)
        if max_amount is not None:
            conditions.append(JarAllocation.amount <= max_amount)
        if conditions:
            stmt = stmt.where(*conditions)
            count_stmt = count_stmt.where(*conditions)
        rows = self.db.execute(
            stmt.order_by(
                Transaction.occurred_at.desc(),
                JarAllocation.created_at.desc(),
            )
            .limit(limit)
            .offset(offset)
        ).all()
        return list(rows), int(self.db.scalar(count_stmt) or 0)

    def sum_history(
        self,
        start: datetime,
        end: datetime,
        jar_id: UUID | None = None,
    ) -> int:
        stmt = (
            select(func.coalesce(func.sum(JarAllocation.amount), 0))
            .join(Transaction, Transaction.id == JarAllocation.transaction_id)
            .where(
                Transaction.occurred_at >= start,
                Transaction.occurred_at < end,
            )
        )
        if jar_id is not None:
            stmt = stmt.where(JarAllocation.jar_id == jar_id)
        return int(self.db.scalar(stmt) or 0)
