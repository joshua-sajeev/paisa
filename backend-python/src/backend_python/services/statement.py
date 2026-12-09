from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from backend_python.errors.transactions import StatementAccountNotFoundError
from backend_python.repositories.account import AccountRepository
from backend_python.repositories.transaction import TransactionRepository
from backend_python.schemas.transaction import (
    AccountStatementRead,
    StatementAccountRead,
    StatementSummaryRead,
    StatementTransactionRead,
    TransactionCategory,
    TransactionType,
)


class StatementService:
    def __init__(self, db: Session):
        self.accounts = AccountRepository(db)
        self.transactions = TransactionRepository(db)

    def get(
        self,
        account_id: UUID,
        *,
        limit: int,
        cursor: UUID | None,
        search: str | None,
        transaction_type: TransactionType | None,
        category: TransactionCategory | None,
        jar_name: str | None,
        jar_id: UUID | None,
        from_date: datetime | None,
        to_date: datetime | None,
        min_amount: int | None,
        max_amount: int | None,
    ) -> AccountStatementRead:
        account = self.accounts.get_by_id(account_id)
        if account is None:
            raise StatementAccountNotFoundError("Account not found")
        rows, total, next_cursor = self.transactions.list_by_account(
            account_id,
            limit=limit,
            cursor=cursor,
            search=search,
            transaction_type=transaction_type,
            category=category,
            jar_name=jar_name,
            jar_id=jar_id,
            from_date=from_date,
            to_date=to_date,
            min_amount=min_amount,
            max_amount=max_amount,
        )
        _, inflow, outflow = self.transactions.summarize_by_account(
            account_id, from_date, to_date
        )
        response = AccountStatementRead(
            account=StatementAccountRead.model_validate(account),
            transactions=[StatementTransactionRead(**row) for row in rows],
            total=total,
            summary=StatementSummaryRead(
                inflow=inflow,
                outflow=outflow,
                net=inflow - outflow,
            ),
            next_cursor=next_cursor,
        )
        # Lazy daily balances are derived cache rows created while serving reads.
        self.transactions.db.commit()
        return response
