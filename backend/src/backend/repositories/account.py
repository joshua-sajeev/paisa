from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from backend.models.account import Account
from backend.models.transaction import Transaction


class AccountRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, account_id: UUID) -> Account | None:
        return self.db.get(Account, account_id)

    def adjust_balance(self, account_id: UUID, delta: int) -> bool:
        stmt = update(Account).where(Account.id == account_id)
        if delta < 0:
            stmt = stmt.where(Account.balance + delta >= 0)
        result = self.db.execute(
            stmt.values(balance=Account.balance + delta, updated_at=func.now())
        )
        return result.rowcount > 0

    def get_all(self, include_archived: bool = False) -> list[Account]:
        stmt = select(Account)

        if not include_archived:
            stmt = stmt.where(Account.is_archived.is_(False))

        stmt = stmt.order_by(
            Account.is_primary.desc(),
            Account.created_at.desc(),
        )

        return list(self.db.scalars(stmt).all())

    def get_primary(self) -> Account | None:
        stmt = select(Account).where(Account.is_primary.is_(True))
        return self.db.scalar(stmt)

    def has_primary(self) -> bool:
        stmt = select(Account.id).where(Account.is_primary.is_(True)).limit(1)

        return self.db.scalar(stmt) is not None

    def get_by_name(
        self,
        name: str,
        exclude_id: UUID | None = None,
    ) -> Account | None:
        stmt = select(Account).where(
            func.lower(func.trim(Account.name)) == name.strip().lower(),
            Account.is_archived.is_(False),
        )

        if exclude_id is not None:
            stmt = stmt.where(Account.id != exclude_id)

        return self.db.scalar(stmt)

    def add(self, account: Account) -> Account:
        self.db.add(account)
        self.db.flush()
        return account

    def flush(self) -> None:
        self.db.flush()

    def delete(self, account: Account) -> None:
        self.db.delete(account)

    def has_transactions(self, account_id: UUID) -> bool:
        stmt = (
            select(Transaction.id)
            .where(
                or_(
                    Transaction.from_account_id == account_id,
                    Transaction.to_account_id == account_id,
                )
            )
            .limit(1)
        )
        return self.db.scalar(stmt) is not None
        self.db.flush()
