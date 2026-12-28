from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.routers.dashboard import _current_month_range
from backend.schemas.account import AccountRead
from backend.schemas.jar import JarSummaryRead
from backend.schemas.transaction import TransactionListItemRead, TransactionListRead


def test_current_month_range_normal_and_december() -> None:
    start, end = _current_month_range(datetime(2026, 6, 15, 12, 0, tzinfo=UTC))
    assert (start.year, start.month, start.day) == (2026, 6, 1)
    assert (end.year, end.month, end.day) == (2026, 7, 1)

    d_start, d_end = _current_month_range(datetime(2026, 12, 31, 23, 0, tzinfo=UTC))
    assert (d_start.year, d_start.month) == (2026, 12)
    assert (d_end.year, d_end.month) == (2027, 1)


def test_get_dashboard_computes_summary_and_payloads(
    authed_client: TestClient, monkeypatch
) -> None:
    acc = AccountRead(
        id=uuid4(),
        name="HDFC",
        icon_key="bank",
        balance=150000,
        is_primary=True,
        is_archived=False,
    )
    jar = JarSummaryRead(
        id=uuid4(),
        name="Essentials",
        icon_key="jar",
        allocation_type="percentage",
        allocation_value=50,
        is_archived=False,
        rollover=True,
        carry_in=0,
        allocated_amount=50000,
        used_amount=20000,
        available_amount=30000,
        used_percentage=40.0,
        available_percentage=60.0,
    )
    txns = TransactionListRead(
        transactions=[
            TransactionListItemRead(
                id=uuid4(),
                name="Salary",
                occurred_at=datetime(2026, 6, 1, 9, 0, tzinfo=UTC),
                type="income",
                amount=100000,
                jar_name=None,
                account="HDFC",
                account_balance=150000,
                category="other",
            ),
            TransactionListItemRead(
                id=uuid4(),
                name="Rent",
                occurred_at=datetime(2026, 6, 2, 9, 0, tzinfo=UTC),
                type="expense",
                amount=25000,
                jar_name="Essentials",
                account="HDFC",
                account_balance=125000,
                category="housing",
            ),
        ],
        total=2,
    )

    acc_svc = MagicMock()
    acc_svc.list_accounts.return_value = [acc]
    jar_svc = MagicMock()
    jar_svc.list_jars.return_value = [jar]
    txn_svc = MagicMock()
    txn_svc.list.side_effect = [txns, txns]

    monkeypatch.setattr("backend.routers.dashboard.AccountService", lambda _s: acc_svc)
    monkeypatch.setattr("backend.routers.dashboard.JarService", lambda _s: jar_svc)
    monkeypatch.setattr(
        "backend.routers.dashboard.TransactionService", lambda _s: txn_svc
    )

    resp = authed_client.get("/api/v1/dashboard")
    assert resp.status_code == 200
    body = resp.json()
    assert body["summary"] == {
        "total_balance": 150000,
        "monthly_income": 100000,
        "monthly_expense": 25000,
        "monthly_savings": 75000,
        "monthly_savings_rate": 75.0,
    }
    assert len(body["accounts"]) == 1
    assert len(body["jars"]) == 1
    assert len(body["recent_transactions"]) == 2
    assert [call.kwargs["limit"] for call in txn_svc.list.call_args_list] == [500, 5]


def test_get_dashboard_zero_income_avoids_division_by_zero(
    authed_client: TestClient, monkeypatch
) -> None:
    acc_svc = MagicMock()
    acc_svc.list_accounts.return_value = []
    jar_svc = MagicMock()
    jar_svc.list_jars.return_value = []
    txn_svc = MagicMock()
    txn_svc.list.return_value = TransactionListRead(transactions=[], total=0)

    monkeypatch.setattr("backend.routers.dashboard.AccountService", lambda _s: acc_svc)
    monkeypatch.setattr("backend.routers.dashboard.JarService", lambda _s: jar_svc)
    monkeypatch.setattr(
        "backend.routers.dashboard.TransactionService", lambda _s: txn_svc
    )

    resp = authed_client.get("/api/v1/dashboard")
    assert resp.status_code == 200
    assert resp.json()["summary"]["monthly_savings_rate"] == 0.0
