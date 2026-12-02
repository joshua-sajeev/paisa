import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend_python.db.base import Base


class JarAllocation(Base):
    __tablename__ = "jar_allocations"

    __table_args__ = (
        CheckConstraint(
            "allocation_type IN ('percentage', 'remainder')",
            name="chk_jar_allocations_allocation_type",
        ),
        CheckConstraint(
            "amount >= 0",
            name="chk_jar_allocations_amount",
        ),
        UniqueConstraint(
            "transaction_id",
            "jar_id",
            name="uq_jar_allocations_transaction_jar",
        ),
        Index(
            "ix_jar_allocations_jar_created",
            "jar_id",
            text("created_at DESC"),
        ),
        Index(
            "ix_jar_allocations_transaction",
            "transaction_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    transaction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("transactions.id", ondelete="RESTRICT"),
        nullable=False,
    )

    jar_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jars.id", ondelete="RESTRICT"),
        nullable=False,
    )

    allocation_type: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    amount: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        nullable=False,
    )
