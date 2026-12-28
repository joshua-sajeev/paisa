import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from backend.errors.transactions import StatementAccountNotFoundError
from backend.schemas.transaction import (
    StatementSummaryRead,
    TransactionCategory,
    TransactionType,
)
from backend.services.statement import StatementService


@pytest.fixture
def mock_accounts() -> MagicMock:
    return MagicMock()


@pytest.fixture
def mock_transactions() -> MagicMock:
    repo = MagicMock()
    return repo


@pytest.fixture
def service(mock_accounts: MagicMock, mock_transactions: MagicMock) -> StatementService:
    svc = StatementService(db=MagicMock())
    svc.accounts = mock_accounts
    svc.transactions = mock_transactions
    return svc


def _fake_account(
    *, account_id: uuid.UUID | None = None, balance: int = 10000
) -> SimpleNamespace:
    return SimpleNamespace(
        id=account_id or uuid.uuid4(),
        name="SBI",
        icon_key="bank",
        balance=balance,
        is_primary=True,
        is_archived=False,
    )


def _fake_row(
    *,
    tx_id: uuid.UUID | None = None,
    name: str = "Salary",
    occurred_at: datetime | None = None,
    tx_type: TransactionType = "income",
    category: TransactionCategory = "other",
    jar_name: str | None = "Needs",
    amount: int = 5000,
    balance_after: int = 15000,
    day_closing_balance: int = 15000,
) -> dict:
    return {
        "id": tx_id or uuid.uuid4(),
        "name": name,
        "occurred_at": occurred_at or datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
        "type": tx_type,
        "category": category,
        "jar_name": jar_name,
        "amount": amount,
        "balance_after": balance_after,
        "day_closing_balance": day_closing_balance,
    }


def _call_get(service: StatementService, account_id: uuid.UUID, **overrides):
    params = {
        "limit": 20,
        "cursor": None,
        "search": None,
        "transaction_type": None,
        "category": None,
        "jar_name": None,
        "jar_id": None,
        "from_date": None,
        "to_date": None,
        "min_amount": None,
        "max_amount": None,
    }
    params.update(overrides)
    return service.get(account_id, **params)


def test_get_account_not_found(
    service: StatementService,
    mock_accounts: MagicMock,
    mock_transactions: MagicMock,
) -> None:
    account_id = uuid.uuid4()
    mock_accounts.get_by_id.return_value = None

    with pytest.raises(StatementAccountNotFoundError):
        _call_get(service, account_id)

    mock_transactions.list_by_account.assert_not_called()
    mock_transactions.db.commit.assert_not_called()


def test_get_empty_statement(
    service: StatementService,
    mock_accounts: MagicMock,
    mock_transactions: MagicMock,
) -> None:
    account = _fake_account(balance=0)
    mock_accounts.get_by_id.return_value = account
    mock_transactions.list_by_account.return_value = ([], 0, None)
    mock_transactions.summarize_by_account.return_value = (0, 0, 0)

    result = _call_get(service, account.id)

    assert result.account.id == account.id
    assert result.transactions == []
    assert result.total == 0
    assert result.summary == StatementSummaryRead(inflow=0, outflow=0, net=0)
    assert result.next_cursor is None
    mock_transactions.db.commit.assert_called_once()


@pytest.mark.parametrize(
    ("inflow", "outflow", "expected_net"),
    [
        (50000, 18500, 31500),
        (10000, 25000, -15000),
    ],
)
def test_get_inflow_outflow_net_summary(
    service: StatementService,
    mock_accounts: MagicMock,
    mock_transactions: MagicMock,
    inflow: int,
    outflow: int,
    expected_net: int,
) -> None:
    account = _fake_account()
    mock_accounts.get_by_id.return_value = account
    mock_transactions.list_by_account.return_value = ([], 0, None)
    mock_transactions.summarize_by_account.return_value = (0, inflow, outflow)

    result = _call_get(service, account.id)

    assert result.summary.inflow == inflow
    assert result.summary.outflow == outflow
    assert result.summary.net == expected_net


def test_get_running_balance_and_day_closing_balance(
    service: StatementService,
    mock_accounts: MagicMock,
    mock_transactions: MagicMock,
) -> None:
    account = _fake_account(balance=13000)
    row_1 = _fake_row(
        name="Coffee",
        tx_type="expense",
        category="food",
        jar_name="Wants",
        amount=2000,
        balance_after=13000,
        day_closing_balance=13000,
    )
    row_2 = _fake_row(
        name="Freelance",
        tx_type="income",
        category="other",
        jar_name=None,
        amount=5000,
        balance_after=15000,
        day_closing_balance=13000,
    )
    mock_accounts.get_by_id.return_value = account
    mock_transactions.list_by_account.return_value = ([row_1, row_2], 2, None)
    mock_transactions.summarize_by_account.return_value = (2, 5000, 2000)

    result = _call_get(service, account.id)

    assert result.total == 2
    assert len(result.transactions) == 2
    assert result.transactions[0].amount == 2000
    assert result.transactions[0].balance_after == 13000
    assert result.transactions[0].day_closing_balance == 13000
    assert result.transactions[0].jar_name == "Wants"
    assert result.transactions[1].amount == 5000
    assert result.transactions[1].balance_after == 15000
    assert result.transactions[1].day_closing_balance == 13000
    assert result.transactions[1].jar_name is None


def test_get_pagination_cursor_and_filters_forwarded(
    service: StatementService,
    mock_accounts: MagicMock,
    mock_transactions: MagicMock,
) -> None:
    account = _fake_account()
    cursor_in = uuid.uuid4()
    cursor_out = uuid.uuid4()
    jar_id = uuid.uuid4()
    from_date = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
    to_date = datetime(2026, 12, 31, 23, 59, tzinfo=UTC)

    mock_accounts.get_by_id.return_value = account
    mock_transactions.list_by_account.return_value = ([_fake_row()], 10, cursor_out)
    mock_transactions.summarize_by_account.return_value = (10, 5000, 0)

    result = _call_get(
        service,
        account.id,
        limit=1,
        cursor=cursor_in,
        search="Sal",
        transaction_type="income",
        category="other",
        jar_name="Needs",
        jar_id=jar_id,
        from_date=from_date,
        to_date=to_date,
        min_amount=100,
        max_amount=10000,
    )

    mock_transactions.list_by_account.assert_called_once_with(
        account.id,
        limit=1,
        cursor=cursor_in,
        search="Sal",
        transaction_type="income",
        category="other",
        jar_name="Needs",
        jar_id=jar_id,
        from_date=from_date,
        to_date=to_date,
        min_amount=100,
        max_amount=10000,
    )
    mock_transactions.summarize_by_account.assert_called_once_with(
        account.id, from_date, to_date
    )
    assert result.next_cursor == cursor_out
