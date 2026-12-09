import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend_python.db.base import Base


class Transaction(Base):
    __tablename__ = "transactions"

    __table_args__ = (
        CheckConstraint(
            "type IN ('income', 'expense', 'transfer')",
            name="chk_transactions_type",
        ),
        CheckConstraint(
            """
            category IN (
                'food', 'transport', 'entertainment', 'groceries',
                'health', 'transfer', 'donation', 'investment',
                'housing', 'other'
            )
            """,
            name="chk_transactions_category",
        ),
        CheckConstraint(
            "amount > 0",
            name="chk_transactions_amount",
        ),
        CheckConstraint(
            """
            type <> 'income'
            OR (from_account_id IS NULL AND to_account_id IS NOT NULL)
            """,
            name="chk_transactions_income_accounts",
        ),
        CheckConstraint(
            """
            type <> 'expense'
            OR (from_account_id IS NOT NULL AND to_account_id IS NULL)
            """,
            name="chk_transactions_expense_accounts",
        ),
        CheckConstraint(
            """
            type <> 'transfer'
            OR (
                from_account_id IS NOT NULL
                AND to_account_id IS NOT NULL
                AND from_account_id <> to_account_id
            )
            """,
            name="chk_transactions_transfer_accounts",
        ),
        Index("idx_transactions_from_account", "from_account_id"),
        Index("idx_transactions_to_account", "to_account_id"),
        Index(
            "idx_transactions_from_account_occurred_at",
            "from_account_id",
            "occurred_at",
        ),
        Index(
            "idx_transactions_to_account_occurred_at",
            "to_account_id",
            "occurred_at",
        ),
        Index("idx_transactions_jar", "jar_id"),
        Index(
            "idx_transactions_expense_jar_covering",
            "jar_id",
            postgresql_include=["amount"],
            postgresql_where=text("type = 'expense' AND jar_id IS NOT NULL"),
        ),
        Index("idx_transactions_occurred_at", "occurred_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    name: Mapped[str] = mapped_column(String, nullable=False)
    type: Mapped[str] = mapped_column(String, nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False)

    from_account_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("accounts.id", ondelete="RESTRICT"),
        nullable=True,
    )

    to_account_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("accounts.id", ondelete="RESTRICT"),
        nullable=True,
    )

    jar_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jars.id", ondelete="RESTRICT"),
        nullable=True,
    )

    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    is_master_income: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        onupdate=func.now(),
        nullable=False,
    )
