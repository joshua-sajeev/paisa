from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.errors.transactions import (
    InsufficientBalanceError,
    InvalidTransactionError,
    TransactionNotFoundError,
)
from backend.models.jar_allocation import JarAllocation
from backend.models.transaction import Transaction
from backend.repositories.account import AccountRepository
from backend.repositories.jar import JarRepository
from backend.repositories.jar_allocation import JarAllocationRepository
from backend.repositories.transaction import TransactionRepository
from backend.schemas.transaction import (
    TransactionCategory,
    TransactionCreate,
    TransactionListRead,
    TransactionRead,
    TransactionType,
    TransactionUpdate,
)
from backend.services.jar import JarService

IST = ZoneInfo("Asia/Kolkata")


class TransactionService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = TransactionRepository(db)
        self.account_repository = AccountRepository(db)
        self.jar_repository = JarRepository(db)
        self.allocation_repository = JarAllocationRepository(db)
        self.jar_service = JarService(db)

    def create(self, data: TransactionCreate) -> TransactionRead:
        values = data.model_dump()
        txn_type = values["type"]
        is_master_income = values["is_master_income"] and txn_type == "income"
        txn = Transaction(
            name=self._valid_name(values["name"]),
            type=txn_type,
            category=values["category"],
            from_account_id=values["from_account_id"],
            to_account_id=values["to_account_id"],
            jar_id=values["jar_id"],
            amount=values["amount"],
            occurred_at=values["occurred_at"] or datetime.now(UTC),
            is_master_income=is_master_income,
        )
        self._validate(txn)
        try:
            with self.db.begin():
                jar = self._validate_references(txn)
                self.repository.add(txn)
                self._create_allocations(txn, jar=jar)
                self._apply_balances(txn, reverse=False)
                affected = {
                    account_id: txn.occurred_at.astimezone(IST).date()
                    for account_id in (txn.from_account_id, txn.to_account_id)
                    if account_id is not None
                }
                self._invalidate_statement_balances(
                    affected,
                    refresh_today_accounts=(
                        set(affected)
                        if txn.occurred_at.astimezone(IST).date()
                        == datetime.now(IST).date()
                        else set()
                    ),
                )
        except IntegrityError as exc:
            raise InvalidTransactionError("Transaction references are invalid") from exc
        self.db.refresh(txn)
        return TransactionRead.model_validate(txn)

    def update(self, transaction_id: UUID, data: TransactionUpdate) -> TransactionRead:
        updates = data.model_dump(exclude_unset=True)
        try:
            with self.db.begin():
                txn = self.repository.get_by_id(transaction_id)
                if txn is None:
                    raise TransactionNotFoundError("Transaction not found")
                old = {
                    "amount": txn.amount,
                    "is_master_income": txn.is_master_income,
                    "jar_id": txn.jar_id,
                    "from_account_id": txn.from_account_id,
                    "to_account_id": txn.to_account_id,
                    "type": txn.type,
                    "occurred_at": txn.occurred_at,
                }
                values = {
                    "name": updates.get("name", txn.name),
                    "category": updates.get("category", txn.category),
                    "from_account_id": updates.get(
                        "from_account_id", txn.from_account_id
                    ),
                    "to_account_id": updates.get("to_account_id", txn.to_account_id),
                    "jar_id": updates.get("jar_id", txn.jar_id),
                    "amount": updates.get("amount", txn.amount),
                    "occurred_at": updates.get("occurred_at", txn.occurred_at),
                    "is_master_income": updates.get(
                        "is_master_income", txn.is_master_income
                    ),
                }
                txn.name = self._valid_name(values["name"])
                txn.category = values["category"]
                txn.from_account_id = values["from_account_id"]
                txn.to_account_id = values["to_account_id"]
                txn.jar_id = values["jar_id"]
                txn.amount = values["amount"]
                txn.occurred_at = values["occurred_at"] or txn.occurred_at
                txn.is_master_income = (
                    values["is_master_income"] and txn.type == "income"
                )
                self._validate(txn)
                jar = self._validate_references(txn)

                allocation_changed = (
                    old["amount"] != txn.amount
                    or old["is_master_income"] != txn.is_master_income
                    or old["jar_id"] != txn.jar_id
                )
                deltas = self._balance_deltas(old, reverse=True)
                for account_id, delta in self._balance_deltas(
                    {
                        "type": txn.type,
                        "from_account_id": txn.from_account_id,
                        "to_account_id": txn.to_account_id,
                        "amount": txn.amount,
                    },
                    reverse=False,
                ).items():
                    deltas[account_id] = deltas.get(account_id, 0) + delta
                self._apply_deltas(deltas)
                if allocation_changed:
                    self.allocation_repository.delete_by_transaction_id(txn.id)
                    self._create_allocations(txn, jar=jar)
                self.repository.save(txn)
                new_day = txn.occurred_at.astimezone(IST).date()
                old_day = old["occurred_at"].astimezone(IST).date()
                affected: dict[UUID, date] = {}
                old_accounts = {
                    old["from_account_id"],
                    old["to_account_id"],
                }
                new_accounts = {txn.from_account_id, txn.to_account_id}
                for account_id in old_accounts:
                    if account_id is not None:
                        affected[account_id] = old_day
                for account_id in new_accounts:
                    if account_id is not None:
                        affected[account_id] = min(
                            affected.get(account_id, new_day), new_day
                        )
                self._invalidate_statement_balances(
                    affected,
                    refresh_today_accounts=(
                        set(affected)
                        if datetime.now(IST).date() in {old_day, new_day}
                        else set()
                    ),
                )
        except IntegrityError as exc:
            raise InvalidTransactionError("Transaction references are invalid") from exc
        self.db.refresh(txn)
        return TransactionRead.model_validate(txn)

    def delete(self, transaction_id: UUID) -> None:
        try:
            with self.db.begin():
                txn = self.repository.get_by_id(transaction_id)
                if txn is None:
                    raise TransactionNotFoundError("Transaction not found")
                self._apply_balances(txn, reverse=True)
                self.allocation_repository.delete_by_transaction_id(txn.id)
                affected = {
                    account_id: txn.occurred_at.astimezone(IST).date()
                    for account_id in (txn.from_account_id, txn.to_account_id)
                    if account_id is not None
                }
                self.repository.delete(txn)
                self._invalidate_statement_balances(
                    affected,
                    refresh_today_accounts=(
                        set(affected)
                        if txn.occurred_at.astimezone(IST).date()
                        == datetime.now(IST).date()
                        else set()
                    ),
                )
        except IntegrityError as exc:
            raise InvalidTransactionError("Transaction could not be deleted") from exc

    def get(self, transaction_id: UUID) -> TransactionRead:
        txn = self.repository.get_by_id(transaction_id)
        if txn is None:
            raise TransactionNotFoundError("Transaction not found")
        return TransactionRead.model_validate(txn)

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
        from_date: datetime | None = None,
        to_date: datetime | None = None,
        min_amount: int | None = None,
        max_amount: int | None = None,
    ) -> TransactionListRead:
        rows, total = self.repository.list(
            limit=limit,
            offset=offset,
            search=search,
            account_id=account_id,
            jar_id=jar_id,
            transaction_type=transaction_type,
            category=category,
            from_date=from_date,
            to_date=to_date,
            min_amount=min_amount,
            max_amount=max_amount,
        )
        return TransactionListRead.model_validate(
            {"transactions": rows, "total": total}
        )

    def _create_allocations(self, txn: Transaction, *, jar: Any = None) -> None:
        if txn.type != "income":
            return
        if txn.is_master_income:
            self.jar_service.allocate_income(txn.id, txn.amount)
        elif txn.jar_id is not None:
            if jar is None:
                jar = self.jar_repository.get_by_id(txn.jar_id)
            if jar is None:
                raise InvalidTransactionError("Jar not found")
            self.allocation_repository.add(
                JarAllocation(
                    transaction_id=txn.id,
                    jar_id=txn.jar_id,
                    allocation_type=jar.allocation_type,
                    amount=txn.amount,
                )
            )

    def _invalidate_statement_balances(
        self,
        affected_days: dict[UUID, date],
        *,
        refresh_today_accounts: set[UUID],
    ) -> None:
        today = datetime.now(IST).date()
        for account_id, from_day in affected_days.items():
            self.repository.invalidate_statement_days(account_id, from_day)
            if account_id in refresh_today_accounts:
                self.repository.get_or_create_statement_day_balance(account_id, today)

    @staticmethod
    def _valid_name(name: str) -> str:
        name = name.strip()
        if not name:
            raise InvalidTransactionError("Transaction name cannot be empty")
        return name

    @staticmethod
    def _validate(txn: Transaction) -> None:
        if txn.amount <= 0:
            raise InvalidTransactionError(
                "Transaction amount must be greater than zero"
            )
        if txn.type == "income" and txn.to_account_id is None:
            raise InvalidTransactionError(
                "Target account is required for income transactions"
            )
        if txn.type == "expense" and txn.from_account_id is None:
            raise InvalidTransactionError(
                "Source account is required for expense transactions"
            )
        if txn.type == "transfer":
            if txn.from_account_id is None or txn.to_account_id is None:
                raise InvalidTransactionError(
                    "Both source and target accounts are required for transfers"
                )
            if txn.from_account_id == txn.to_account_id:
                raise InvalidTransactionError("Cannot transfer to the same account")

    def _validate_references(self, txn: Transaction) -> Any:
        account_ids = {
            account_id
            for account_id in (txn.from_account_id, txn.to_account_id)
            if account_id is not None
        }
        for account_id in account_ids:
            if self.account_repository.get_by_id(account_id) is None:
                raise InvalidTransactionError("Account not found")
        if txn.jar_id is not None:
            jar = self.jar_repository.get_by_id(txn.jar_id)
            if jar is None:
                raise InvalidTransactionError("Jar not found")
            return jar
        return None

    @staticmethod
    def _balance_deltas(
        values: dict[str, Any],
        *,
        reverse: bool,
    ) -> dict[UUID, int]:
        amount = values["amount"]
        if reverse:
            amount = -amount
        deltas: dict[UUID, int] = {}
        if values["type"] == "income":
            deltas[values["to_account_id"]] = amount
        elif values["type"] == "expense":
            deltas[values["from_account_id"]] = -amount
        else:
            deltas[values["from_account_id"]] = -amount
            deltas[values["to_account_id"]] = amount
        return deltas

    def _apply_deltas(self, deltas: dict[UUID, int]) -> None:
        for account_id, delta in deltas.items():
            if delta == 0:
                continue
            if not self.account_repository.adjust_balance(account_id, delta):
                if (
                    delta < 0
                    and self.account_repository.get_by_id(account_id) is not None
                ):
                    raise InsufficientBalanceError("Insufficient account balance")
                raise InvalidTransactionError("Account not found")

    def _apply_balances(
        self,
        txn: Transaction,
        *,
        reverse: bool,
        old: dict[str, Any] | None = None,
    ) -> None:
        values = old or {
            "type": txn.type,
            "from_account_id": txn.from_account_id,
            "to_account_id": txn.to_account_id,
            "amount": txn.amount,
        }
        self._apply_deltas(self._balance_deltas(values, reverse=reverse))
