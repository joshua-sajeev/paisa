from datetime import date
from uuid import UUID

from sqlalchemy import BigInteger, Date, ForeignKey
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from backend_python.db.base import Base


class StatementDayBalance(Base):
    __tablename__ = "statement_day_balances"

    account_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("accounts.id", ondelete="CASCADE"),
        primary_key=True,
    )
    statement_date: Mapped[date] = mapped_column(Date, primary_key=True)
    closing_balance: Mapped[int] = mapped_column(BigInteger, nullable=False)
