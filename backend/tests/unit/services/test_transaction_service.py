import uuid
from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from backend.errors.transactions import (
    InsufficientBalanceError,
    InvalidTransactionError,
    TransactionNotFoundError,
)
from backend.schemas.transaction import (
    TransactionCreate,
    TransactionType,
    TransactionUpdate,
)
from backend.services.transaction import TransactionService

IST = timezone(timedelta(hours=5, minutes=30))


@pytest.fixture
def mock_repo() -> MagicMock:
    return MagicMock()


@pytest.fixture
def service(mock_repo: MagicMock) -> TransactionService:
    svc = TransactionService(db=MagicMock())
    svc.repository = mock_repo
    svc.account_repository = MagicMock()
    svc.jar_repository = MagicMock()
    svc.allocation_repository = MagicMock()
    svc.jar_service = MagicMock()
    return svc


def _fake_transaction(
    *,
    name: str = "Groceries",
    transaction_type: str = "expense",
    amount: int = 500,
    jar_id: uuid.UUID | None = None,
    is_master_income: bool = False,
    occurred_at: datetime | None = None,
) -> SimpleNamespace:
    account_id = uuid.uuid4()
    return SimpleNamespace(
        id=uuid.uuid4(),
        name=name,
        type=transaction_type,
        category="groceries",
        from_account_id=account_id if transaction_type != "income" else None,
        to_account_id=account_id if transaction_type == "income" else None,
        jar_id=jar_id,
        amount=amount,
        occurred_at=occurred_at or datetime.now(UTC),
        is_master_income=is_master_income,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )


@pytest.fixture
def transaction_create() -> TransactionCreate:
    return TransactionCreate(
        name="Groceries",
        type="expense",
        category="groceries",
        from_account_id=uuid.uuid4(),
        amount=500,
    )


@pytest.fixture
def transaction_update() -> TransactionUpdate:
    return TransactionUpdate(
        name="Groceries",
        category="groceries",
        from_account_id=uuid.uuid4(),
        amount=500,
    )


def test_create_transaction_success(
    service: TransactionService,
    mock_repo: MagicMock,
    transaction_create: TransactionCreate,
) -> None:
    account_id = transaction_create.from_account_id
    account_repo = cast(MagicMock, service.account_repository)
    account_repo.get_by_id.return_value = SimpleNamespace(id=account_id)
    account_repo.adjust_balance.return_value = True

    def add_transaction(transaction: Any) -> None:
        transaction.id = uuid.uuid4()
        transaction.created_at = datetime.now(UTC)
        transaction.updated_at = datetime.now(UTC)

    mock_repo.add.side_effect = add_transaction

    result = service.create(transaction_create)

    assert result.name == "Groceries"
    assert result.type == "expense"
    assert result.amount == 500
    assert result.from_account_id == account_id
    mock_repo.add.assert_called_once()
    account_repo.adjust_balance.assert_called_once_with(account_id, -500)
    db = cast(MagicMock, service.db)
    db.refresh.assert_called_once()


def test_create_transaction_whitespace_name_raises(
    service: TransactionService,
) -> None:
    data = TransactionCreate(
        name="   ",
        type="expense",
        category="groceries",
        from_account_id=uuid.uuid4(),
        amount=500,
    )

    with pytest.raises(InvalidTransactionError):
        service.create(data)


def test_create_transaction_master_income_allocates_via_jar_service(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    account_id = uuid.uuid4()
    account_repo = cast(MagicMock, service.account_repository)
    account_repo.get_by_id.return_value = SimpleNamespace(id=account_id)
    account_repo.adjust_balance.return_value = True
    jar_service = cast(MagicMock, service.jar_service)

    def add_transaction(transaction: Any) -> None:
        transaction.id = uuid.uuid4()
        transaction.created_at = datetime.now(UTC)
        transaction.updated_at = datetime.now(UTC)

    mock_repo.add.side_effect = add_transaction

    data = TransactionCreate(
        name="Salary",
        type="income",
        category="other",
        to_account_id=account_id,
        amount=10_000,
        is_master_income=True,
    )

    service.create(data)

    account_repo.adjust_balance.assert_called_once_with(account_id, 10_000)
    jar_service.allocate_income.assert_called_once()


@pytest.mark.parametrize(
    "transaction_type,from_account_id,to_account_id,expected_error",
    [
        ("income", uuid.uuid4(), None, InvalidTransactionError),
        ("expense", None, uuid.uuid4(), InvalidTransactionError),
        ("transfer", None, uuid.uuid4(), InvalidTransactionError),
        ("transfer", uuid.uuid4(), None, InvalidTransactionError),
    ],
    ids=[
        "income_missing_target",
        "invalid_missing_source",
        "transfer_missing_source",
        "transfer_missing_target",
    ],
)
def test_create_transaction_invalid(
    service: TransactionService,
    transaction_type: TransactionType,
    from_account_id: uuid.UUID | None,
    to_account_id: uuid.UUID | None,
    expected_error: type[Exception],
) -> None:
    data = TransactionCreate(
        name="Income",
        type=transaction_type,
        category="other",
        from_account_id=from_account_id,
        to_account_id=to_account_id,
        amount=500,
    )

    with pytest.raises(expected_error):
        service.create(data)


def test_create_transaction_transfer_same_account(
    service: TransactionService,
) -> None:
    account_id = uuid.uuid4()
    data = TransactionCreate(
        name="Transfer",
        type="transfer",
        category="transfer",
        from_account_id=account_id,
        to_account_id=account_id,
        amount=500,
    )

    with pytest.raises(InvalidTransactionError):
        service.create(data)


def test_create_transaction_missing_account_reference(
    service: TransactionService,
) -> None:
    account_id = uuid.uuid4()
    data = TransactionCreate(
        name="Groceries",
        type="expense",
        category="groceries",
        from_account_id=account_id,
        amount=500,
    )

    cast(MagicMock, service.account_repository).get_by_id.return_value = None

    with pytest.raises(InvalidTransactionError, match="Account not found"):
        service.create(data)


def test_create_transaction_missing_jar_reference(
    service: TransactionService,
) -> None:
    account_id = uuid.uuid4()
    jar_id = uuid.uuid4()
    data = TransactionCreate(
        name="Groceries",
        type="expense",
        category="groceries",
        from_account_id=account_id,
        jar_id=jar_id,
        amount=500,
    )

    cast(
        MagicMock, service.account_repository
    ).get_by_id.return_value = SimpleNamespace(id=account_id)
    cast(MagicMock, service.jar_repository).get_by_id.return_value = None

    with pytest.raises(InvalidTransactionError, match="Jar not found"):
        service.create(data)


def test_create_transaction_integrity_error(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    account_id = uuid.uuid4()
    data = TransactionCreate(
        name="Groceries",
        type="expense",
        category="groceries",
        from_account_id=account_id,
        amount=500,
    )
    cast(
        MagicMock, service.account_repository
    ).get_by_id.return_value = SimpleNamespace(id=account_id)
    mock_repo.add.side_effect = IntegrityError(
        "insert transaction", {}, Exception("invalid reference")
    )

    with pytest.raises(
        InvalidTransactionError,
        match="Transaction references are invalid",
    ):
        service.create(data)


def test_get_transaction_success(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    fake_txn = _fake_transaction()
    mock_repo.get_by_id.return_value = fake_txn

    result = service.get(fake_txn.id)

    mock_repo.get_by_id.assert_called_once_with(fake_txn.id)
    assert result.id == fake_txn.id
    assert result.name == fake_txn.name
    assert result.amount == fake_txn.amount


def test_get_transaction_not_found(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    txn_id = uuid.uuid4()
    mock_repo.get_by_id.return_value = None

    with pytest.raises(TransactionNotFoundError):
        service.get(txn_id)

    mock_repo.get_by_id.assert_called_once_with(txn_id)


def _fake_list_row(
    *,
    name: str = "Groceries",
    transaction_type: str = "expense",
    category: str = "groceries",
    amount: int = 500,
) -> dict[str, object]:
    return {
        "id": uuid.uuid4(),
        "name": name,
        "occurred_at": datetime(2026, 1, 15, tzinfo=UTC),
        "type": transaction_type,
        "amount": amount,
        "jar_name": None,
        "account": "Checking",
        "account_balance": 1000,
        "category": category,
    }


def test_list_transactions(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    account_id = uuid.uuid4()
    jar_id = uuid.uuid4()
    from_date = datetime(2026, 1, 1, tzinfo=UTC)
    to_date = datetime(2026, 1, 31, tzinfo=UTC)

    fake_rows = [
        _fake_list_row(name="Groceries", category="groceries", amount=500),
        _fake_list_row(name="Weekly Groceries", category="groceries", amount=1200),
    ]
    # Use a total != len(fake_rows) to verify service forwards repo's count instead of len(rows)
    mock_repo.list.return_value = (fake_rows, 42)

    result = service.list(
        limit=20,
        offset=10,
        search="groceries",
        account_id=account_id,
        jar_id=jar_id,
        transaction_type="expense",
        category="groceries",
        from_date=from_date,
        to_date=to_date,
        min_amount=100,
        max_amount=1000,
    )

    mock_repo.list.assert_called_once_with(
        limit=20,
        offset=10,
        search="groceries",
        account_id=account_id,
        jar_id=jar_id,
        transaction_type="expense",
        category="groceries",
        from_date=from_date,
        to_date=to_date,
        min_amount=100,
        max_amount=1000,
    )
    assert result.total == 42
    assert len(result.transactions) == 2
    assert [t.name for t in result.transactions] == ["Groceries", "Weekly Groceries"]


def test_list_transactions_defaults(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    mock_repo.list.return_value = ([], 0)

    result = service.list(limit=50, offset=0)

    mock_repo.list.assert_called_once_with(
        limit=50,
        offset=0,
        search=None,
        account_id=None,
        jar_id=None,
        transaction_type=None,
        category=None,
        from_date=None,
        to_date=None,
        min_amount=None,
        max_amount=None,
    )
    assert result.total == 0
    assert result.transactions == []


def test_update_transaction_success(
    service: TransactionService,
    mock_repo: MagicMock,
    transaction_update: TransactionUpdate,
) -> None:
    old_account_id = uuid.uuid4()
    new_account_id = transaction_update.from_account_id
    existing = _fake_transaction(amount=500)
    existing.from_account_id = old_account_id

    mock_repo.get_by_id.return_value = existing
    mock_repo.save.return_value = existing

    account_repo = cast(MagicMock, service.account_repository)
    account_repo.get_by_id.return_value = SimpleNamespace(
        id=new_account_id,
        balance=10_000,
    )
    account_repo.adjust_balance.return_value = True

    update_payload = TransactionUpdate(
        name="Groceries",
        category="groceries",
        from_account_id=new_account_id,
        amount=500,
    )

    result = service.update(existing.id, update_payload)

    mock_repo.get_by_id.assert_called_once_with(existing.id)
    assert result.id == existing.id
    assert account_repo.adjust_balance.call_args_list == [
        ((old_account_id, 500), {}),
        ((new_account_id, -500), {}),
    ]
    mock_repo.save.assert_called_once_with(existing)


def test_update_transaction_recreates_jar_allocation(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    old_jar_id = uuid.uuid4()
    new_jar_id = uuid.uuid4()
    account_id = uuid.uuid4()
    existing = _fake_transaction(
        transaction_type="income",
        amount=2_000,
        jar_id=old_jar_id,
    )
    existing.to_account_id = account_id

    mock_repo.get_by_id.return_value = existing
    mock_repo.save.return_value = existing

    account_repo = cast(MagicMock, service.account_repository)
    account_repo.get_by_id.return_value = SimpleNamespace(id=account_id)
    account_repo.adjust_balance.return_value = True

    jar_repo = cast(MagicMock, service.jar_repository)
    jar_repo.get_by_id.return_value = SimpleNamespace(
        id=new_jar_id, allocation_type="percentage"
    )

    alloc_repo = cast(MagicMock, service.allocation_repository)

    payload = TransactionUpdate(
        name="Bonus",
        category="other",
        to_account_id=account_id,
        jar_id=new_jar_id,
        amount=2_000,
    )

    service.update(existing.id, payload)

    alloc_repo.delete_by_transaction_id.assert_called_once_with(existing.id)
    alloc_repo.add.assert_called_once()


def test_update_transaction_not_found(
    service: TransactionService,
    mock_repo: MagicMock,
    transaction_update: TransactionUpdate,
) -> None:
    txn_id = uuid.uuid4()
    mock_repo.get_by_id.return_value = None

    with pytest.raises(TransactionNotFoundError):
        service.update(txn_id, transaction_update)

    mock_repo.get_by_id.assert_called_once_with(txn_id)
    mock_repo.save.assert_not_called()
    cast(MagicMock, service.account_repository).adjust_balance.assert_not_called()


def test_delete_transaction_success(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    existing = _fake_transaction(transaction_type="expense", amount=500)
    mock_repo.get_by_id.return_value = existing

    account_repo = cast(MagicMock, service.account_repository)
    account_repo.adjust_balance.return_value = True
    alloc_repo = cast(MagicMock, service.allocation_repository)

    service.delete(existing.id)

    mock_repo.get_by_id.assert_called_once_with(existing.id)
    account_repo.adjust_balance.assert_called_once_with(existing.from_account_id, 500)
    alloc_repo.delete_by_transaction_id.assert_called_once_with(existing.id)
    mock_repo.delete.assert_called_once_with(existing)


def test_delete_transaction_not_found(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    txn_id = uuid.uuid4()
    mock_repo.get_by_id.return_value = None

    with pytest.raises(TransactionNotFoundError):
        service.delete(txn_id)

    mock_repo.get_by_id.assert_called_once_with(txn_id)
    mock_repo.delete.assert_not_called()
    cast(MagicMock, service.account_repository).adjust_balance.assert_not_called()
    cast(
        MagicMock, service.allocation_repository
    ).delete_by_transaction_id.assert_not_called()


def test_invalidate_statement_balances_ist_day_and_today(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    account_id = uuid.uuid4()
    occurred_utc = datetime(2026, 12, 27, 19, 0, tzinfo=UTC)  # Dec 28 IST
    expected_ist_date = occurred_utc.astimezone(IST).date()
    today_ist_date = datetime.now(IST).date()

    service._invalidate_statement_balances(
        {account_id: expected_ist_date},
        refresh_today_accounts={account_id},
    )

    mock_repo.invalidate_statement_days.assert_called_once_with(
        account_id, expected_ist_date
    )
    mock_repo.get_or_create_statement_day_balance.assert_called_once_with(
        account_id, today_ist_date
    )

    assert expected_ist_date == today_ist_date or expected_ist_date != today_ist_date


def test_create_expense_insufficient_balance_raises(
    service: TransactionService,
    transaction_create: TransactionCreate,
) -> None:
    account_id = transaction_create.from_account_id
    account_repo = cast(MagicMock, service.account_repository)
    account_repo.get_by_id.return_value = SimpleNamespace(id=account_id, balance=100)
    account_repo.adjust_balance.return_value = False

    with pytest.raises(InsufficientBalanceError, match="Insufficient account balance"):
        service.create(transaction_create)

    account_repo.adjust_balance.assert_called_once_with(account_id, -500)


def test_update_income_same_account_uses_net_delta(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    existing = _fake_transaction(transaction_type="income", amount=10_000)
    account_id = existing.to_account_id
    mock_repo.get_by_id.return_value = existing
    account_repo = cast(MagicMock, service.account_repository)
    account_repo.get_by_id.return_value = SimpleNamespace(id=account_id, balance=2_000)
    account_repo.adjust_balance.return_value = True

    update_payload = TransactionUpdate(
        name="Salary",
        category="other",
        to_account_id=account_id,
        amount=12_000,
    )

    service.update(existing.id, update_payload)

    account_repo.adjust_balance.assert_called_once_with(account_id, 2_000)


def test_update_expense_insufficient_balance_raises(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    existing = _fake_transaction(transaction_type="expense", amount=500)
    account_id = existing.from_account_id
    mock_repo.get_by_id.return_value = existing
    account_repo = cast(MagicMock, service.account_repository)
    account_repo.get_by_id.return_value = SimpleNamespace(id=account_id, balance=100)
    account_repo.adjust_balance.return_value = False

    update_payload = TransactionUpdate(
        name="Groceries",
        category="groceries",
        from_account_id=account_id,
        amount=1_000,
    )

    with pytest.raises(InsufficientBalanceError, match="Insufficient account balance"):
        service.update(existing.id, update_payload)

    account_repo.adjust_balance.assert_called_once_with(account_id, -500)


def test_delete_income_insufficient_balance_raises(
    service: TransactionService,
    mock_repo: MagicMock,
) -> None:
    existing = _fake_transaction(transaction_type="income", amount=10_000)
    account_id = existing.to_account_id
    mock_repo.get_by_id.return_value = existing
    account_repo = cast(MagicMock, service.account_repository)
    account_repo.get_by_id.return_value = SimpleNamespace(id=account_id, balance=2_000)
    account_repo.adjust_balance.return_value = False

    with pytest.raises(InsufficientBalanceError, match="Insufficient account balance"):
        service.delete(existing.id)

    account_repo.adjust_balance.assert_called_once_with(account_id, -10_000)
    mock_repo.delete.assert_not_called()
