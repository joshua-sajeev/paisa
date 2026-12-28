from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import and_, case, delete, false, func, or_, select, true, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from backend.models.account import Account
from backend.models.jar import Jar
from backend.models.statement_day_balance import StatementDayBalance
from backend.models.transaction import Transaction
from backend.schemas.transaction import TransactionCategory, TransactionType

IST = ZoneInfo("Asia/Kolkata")


class TransactionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, transaction_id: UUID) -> Transaction | None:
        return self.db.get(Transaction, transaction_id)

    def add(self, transaction: Transaction) -> Transaction:
        self.db.add(transaction)
        self.db.flush()
        return transaction

    def save(self, transaction: Transaction) -> None:
        self.db.flush()

    def delete(self, transaction: Transaction) -> None:
        self.db.delete(transaction)
        self.db.flush()

    def list(
        self,
        *,
        limit: int,
        offset: int,
        search: str | None = None,
        account_id: UUID | None = None,
        jar_id: UUID | None = None,
        transaction_type: TransactionType | None = None,
        category: TransactionCategory | None = None,
        jar_name: str | None = None,
        from_date: datetime | None = None,
        to_date: datetime | None = None,
        min_amount: int | None = None,
        max_amount: int | None = None,
    ) -> tuple[list[dict[str, object]], int]:
        from_account = aliased(Account)
        to_account = aliased(Account)
        conditions = self._filters(
            Transaction,
            search=search,
            account_id=account_id,
            jar_id=jar_id,
            transaction_type=transaction_type,
            category=category,
            jar_name=jar_name,
            from_date=from_date,
            to_date=to_date,
            min_amount=min_amount,
            max_amount=max_amount,
        )
        stmt = (
            select(
                Transaction,
                Jar.name,
                from_account.name,
                to_account.name,
                from_account.balance,
                to_account.balance,
            )
            .outerjoin(Jar, Jar.id == Transaction.jar_id)
            .outerjoin(from_account, from_account.id == Transaction.from_account_id)
            .outerjoin(to_account, to_account.id == Transaction.to_account_id)
            .where(*conditions)
            .order_by(
                Transaction.occurred_at.desc(),
                Transaction.created_at.desc(),
                Transaction.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        rows = self.db.execute(stmt).all()
        count_stmt = select(func.count()).select_from(Transaction).where(*conditions)
        total = int(self.db.scalar(count_stmt) or 0)
        items = []
        for txn, row_jar_name, from_name, to_name, from_balance, to_balance in rows:
            if txn.type == "income":
                account, balance = to_name or "", to_balance
            elif txn.type == "expense":
                account, balance = from_name or "", from_balance
            elif txn.type == "transfer":
                account, balance = f"{from_name or ''} -> {to_name or ''}", None
            else:
                account, balance = "", None
            items.append(
                {
                    "id": txn.id,
                    "name": txn.name,
                    "occurred_at": txn.occurred_at,
                    "type": txn.type,
                    "amount": txn.amount,
                    "jar_name": row_jar_name,
                    "account": account,
                    "account_balance": balance,
                    "category": txn.category,
                }
            )
        return items, total

    def list_by_account(
        self,
        account_id: UUID,
        *,
        limit: int,
        cursor: UUID | None = None,
        search: str | None = None,
        transaction_type: TransactionType | None = None,
        category: TransactionCategory | None = None,
        jar_name: str | None = None,
        jar_id: UUID | None = None,
        from_date: datetime | None = None,
        to_date: datetime | None = None,
        min_amount: int | None = None,
        max_amount: int | None = None,
    ) -> tuple[list[dict[str, object]], int, UUID | None]:
        conditions = self._filters(
            Transaction,
            account_id=account_id,
            search=search,
            jar_id=jar_id,
            transaction_type=transaction_type,
            category=category,
            jar_name=jar_name,
            from_date=from_date,
            to_date=to_date,
            min_amount=min_amount,
            max_amount=max_amount,
        )
        if cursor is not None:
            cursor_txn = self.db.get(Transaction, cursor)
            if cursor_txn is None or account_id not in (
                cursor_txn.from_account_id,
                cursor_txn.to_account_id,
            ):
                raise ValueError("Statement cursor is invalid")
            conditions.append(
                tuple_(
                    Transaction.occurred_at,
                    Transaction.created_at,
                    Transaction.id,
                )
                < tuple_(cursor_txn.occurred_at, cursor_txn.created_at, cursor_txn.id)
            )
        page = self.db.execute(
            select(Transaction.id, Transaction.occurred_at)
            .where(*conditions)
            .order_by(
                Transaction.occurred_at.desc(),
                Transaction.created_at.desc(),
                Transaction.id.desc(),
            )
            .limit(limit + 1)
        ).all()
        has_more = len(page) > limit
        page = page[:limit]
        count_conditions = self._filters(
            Transaction,
            search=search,
            account_id=account_id,
            jar_id=jar_id,
            transaction_type=transaction_type,
            category=category,
            jar_name=jar_name,
            from_date=from_date,
            to_date=to_date,
            min_amount=min_amount,
            max_amount=max_amount,
        )
        total = int(
            self.db.scalar(
                select(func.count()).select_from(Transaction).where(*count_conditions)
            )
            or 0
        )
        if not page:
            return [], total, None

        account = self.db.get(Account, account_id)
        assert account is not None
        statement_days = sorted(
            {occurred_at.astimezone(IST).date() for _, occurred_at in page},
            reverse=True,
        )
        for statement_day in statement_days:
            self._get_or_create_day_balance(account, statement_day)

        txn = aliased(Transaction)
        later_txn = aliased(Transaction)
        txn_day = func.date(func.timezone("Asia/Kolkata", txn.occurred_at))
        day_start = func.timezone(
            "Asia/Kolkata",
            func.date_trunc("day", func.timezone("Asia/Kolkata", txn.occurred_at)),
        )
        later_signed_amount = case(
            (later_txn.to_account_id == account_id, later_txn.amount),
            (later_txn.from_account_id == account_id, -later_txn.amount),
            else_=0,
        )
        later_amount = (
            select(func.coalesce(func.sum(later_signed_amount), 0))
            .where(
                or_(
                    later_txn.from_account_id == account_id,
                    later_txn.to_account_id == account_id,
                ),
                later_txn.occurred_at >= day_start,
                later_txn.occurred_at < day_start + timedelta(days=1),
                tuple_(later_txn.occurred_at, later_txn.created_at, later_txn.id)
                > tuple_(txn.occurred_at, txn.created_at, txn.id),
            )
            .correlate(txn)
            .scalar_subquery()
        )
        day_balance = aliased(StatementDayBalance)
        from_account = aliased(Account)
        to_account = aliased(Account)
        stmt = (
            select(
                txn,
                day_balance.closing_balance - later_amount,
                day_balance.closing_balance,
                Jar.name,
                from_account.name,
                to_account.name,
            )
            .join(
                day_balance,
                and_(
                    day_balance.account_id == account_id,
                    day_balance.statement_date == txn_day,
                ),
            )
            .outerjoin(Jar, Jar.id == txn.jar_id)
            .outerjoin(from_account, from_account.id == txn.from_account_id)
            .outerjoin(to_account, to_account.id == txn.to_account_id)
            .where(txn.id.in_([txn_id for txn_id, _ in page]))
            .order_by(txn.occurred_at.desc(), txn.created_at.desc(), txn.id.desc())
        )
        rows = self.db.execute(stmt).all()
        items = []
        for txn, balance, day_closing_balance, row_jar_name, from_name, to_name in rows:
            if txn.type == "transfer":
                account_name = to_name if txn.to_account_id == account_id else from_name
            elif txn.type == "income":
                account_name = to_name
            else:
                account_name = from_name
            items.append(
                {
                    "id": txn.id,
                    "name": txn.name,
                    "occurred_at": txn.occurred_at,
                    "type": txn.type,
                    "amount": txn.amount
                    if txn.to_account_id == account_id
                    else -txn.amount,
                    "jar_name": row_jar_name,
                    "account": account_name or "",
                    "balance_after": balance,
                    "day_closing_balance": day_closing_balance,
                    "category": txn.category,
                }
            )
        return items, total, page[-1][0] if has_more else None

    def invalidate_statement_days(self, account_id: UUID, from_day: date) -> None:
        self.db.execute(
            delete(StatementDayBalance).where(
                StatementDayBalance.account_id == account_id,
                StatementDayBalance.statement_date >= from_day,
            )
        )

    def get_or_create_statement_day_balance(
        self, account_id: UUID, statement_day: date
    ) -> int:
        account = self.db.get(Account, account_id)
        if account is None:
            return 0
        return self._get_or_create_day_balance(account, statement_day)

    def _get_or_create_day_balance(self, account: Account, statement_day: date) -> int:
        cached = self.db.get(StatementDayBalance, (account.id, statement_day))
        if cached is not None:
            return cached.closing_balance

        newer = self.db.scalar(
            select(StatementDayBalance)
            .where(
                StatementDayBalance.account_id == account.id,
                StatementDayBalance.statement_date > statement_day,
            )
            .order_by(StatementDayBalance.statement_date)
            .limit(1)
        )
        if newer is not None:
            anchor_day = newer.statement_date
            anchor_balance = newer.closing_balance
        else:
            latest_occurred_at = self.db.scalar(
                select(func.max(Transaction.occurred_at)).where(
                    or_(
                        Transaction.from_account_id == account.id,
                        Transaction.to_account_id == account.id,
                    )
                )
            )
            anchor_day = (
                latest_occurred_at.astimezone(IST).date()
                if latest_occurred_at is not None
                else statement_day
            )
            anchor_balance = account.balance

        if statement_day >= anchor_day:
            closing_balance = anchor_balance
        else:
            start_after_day = datetime.combine(
                statement_day + timedelta(days=1), time.min, IST
            ).astimezone(UTC)
            end_after_anchor = datetime.combine(
                anchor_day + timedelta(days=1), time.min, IST
            ).astimezone(UTC)
            delta = case(
                (Transaction.to_account_id == account.id, Transaction.amount),
                (Transaction.from_account_id == account.id, -Transaction.amount),
                else_=0,
            )
            later_net = self.db.scalar(
                select(func.coalesce(func.sum(delta), 0)).where(
                    or_(
                        Transaction.from_account_id == account.id,
                        Transaction.to_account_id == account.id,
                    ),
                    Transaction.occurred_at >= start_after_day,
                    Transaction.occurred_at < end_after_anchor,
                )
            )
            closing_balance = anchor_balance - int(later_net or 0)

        self.db.execute(
            insert(StatementDayBalance)
            .values(
                account_id=account.id,
                statement_date=statement_day,
                closing_balance=closing_balance,
            )
            .on_conflict_do_nothing(index_elements=["account_id", "statement_date"])
        )
        return int(
            self.db.scalar(
                select(StatementDayBalance.closing_balance).where(
                    StatementDayBalance.account_id == account.id,
                    StatementDayBalance.statement_date == statement_day,
                )
            )
            or 0
        )

    def summarize_by_account(
        self,
        account_id: UUID,
        from_date: datetime | None,
        to_date: datetime | None,
    ) -> tuple[int, int, int]:
        is_inflow = Transaction.to_account_id == account_id
        before_range = (
            Transaction.occurred_at < from_date if from_date is not None else false()
        )
        range_conditions = []
        if from_date is not None:
            range_conditions.append(Transaction.occurred_at >= from_date)
        if to_date is not None:
            range_conditions.append(Transaction.occurred_at < to_date)
        in_range = and_(*range_conditions) if range_conditions else true()
        stmt = select(
            func.coalesce(
                func.sum(
                    case((is_inflow, Transaction.amount), else_=-Transaction.amount)
                ).filter(before_range),
                0,
            ),
            func.coalesce(func.sum(Transaction.amount).filter(in_range & is_inflow), 0),
            func.coalesce(
                func.sum(Transaction.amount).filter(
                    in_range & (Transaction.from_account_id == account_id)
                ),
                0,
            ),
        ).where(
            or_(
                Transaction.from_account_id == account_id,
                Transaction.to_account_id == account_id,
            )
        )
        opening, inflow, outflow = self.db.execute(stmt).one()
        return int(opening or 0), int(inflow or 0), int(outflow or 0)

    @staticmethod
    def _filters(
        model: Any,
        *,
        search: str | None,
        account_id: UUID | None = None,
        jar_id: UUID | None,
        transaction_type: TransactionType | None,
        category: TransactionCategory | None,
        jar_name: str | None = None,
        from_date: datetime | None,
        to_date: datetime | None,
        min_amount: int | None,
        max_amount: int | None,
    ) -> list[Any]:
        conditions: list[Any] = []
        if search:
            conditions.append(model.name.ilike(f"%{search}%"))
        if account_id is not None:
            conditions.append(
                or_(
                    model.from_account_id == account_id,
                    model.to_account_id == account_id,
                )
            )
        if jar_id is not None:
            conditions.append(model.jar_id == jar_id)
        if jar_name:
            conditions.append(
                model.jar_id.in_(select(Jar.id).where(Jar.name == jar_name))
            )
        if transaction_type is not None:
            conditions.append(model.type == transaction_type)
        if category is not None:
            conditions.append(model.category == category)
        if from_date is not None:
            conditions.append(model.occurred_at >= from_date)
        if to_date is not None:
            conditions.append(model.occurred_at < to_date)
        if min_amount is not None:
            conditions.append(model.amount >= min_amount)
        if max_amount is not None:
            conditions.append(model.amount <= max_amount)
        return conditions
