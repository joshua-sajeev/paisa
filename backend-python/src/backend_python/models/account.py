import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend_python.db.base import Base


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(
            "NOT (is_primary IS TRUE AND is_archived IS TRUE)",
            name="ck_accounts_primary_not_archived",
        ),
        Index(
            "uq_accounts_single_primary",
            "is_primary",
            unique=True,
            postgresql_where=text("is_primary IS TRUE"),
        ),
        Index(
            "uq_accounts_unarchived_name",
            text("lower(btrim(name))"),
            unique=True,
            postgresql_where=text("is_archived IS FALSE"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    icon_key: Mapped[str] = mapped_column(String, default="bank", nullable=False)
    balance: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        onupdate=func.now(),
        nullable=False,
    )
