import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    SmallInteger,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend_python.db.base import Base


class Jar(Base):
    __tablename__ = "jars"

    __table_args__ = (
        CheckConstraint(
            "allocation_type IN ('percentage', 'remainder')",
            name="chk_jar_allocation_type",
        ),
        CheckConstraint(
            """
            (allocation_type = 'percentage' AND allocation_value BETWEEN 1 AND 99)
            OR
            (allocation_type = 'remainder' AND allocation_value = 0)
            """,
            name="chk_jar_allocation_value",
        ),
        Index(
            "uq_active_jar_name",
            text("lower(trim(name))"),
            unique=True,
            postgresql_where=text("is_archived = false"),
        ),
        Index(
            "uq_active_remainder_jar",
            "allocation_type",
            unique=True,
            postgresql_where=text(
                "allocation_type = 'remainder' AND is_archived = false"
            ),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    name: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    icon_key: Mapped[str] = mapped_column(
        String,
        default="jar",
        server_default=text("'jar'"),
        nullable=False,
    )

    allocation_type: Mapped[str] = mapped_column(
        String,
        nullable=False,
    )

    allocation_value: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
    )

    is_archived: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )

    rollover: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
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
