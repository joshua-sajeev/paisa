from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.routers.transaction import (
    _global_filters,
    _optional_int,
    _optional_uuid,
    _parse_time,
)
from backend.schemas.transaction import (
    AccountStatementRead,
    StatementAccountRead,
    StatementSummaryRead,
    TransactionListRead,
    TransactionRead,
)


def _sample_txn(txn_id=None, account_id=None) -> TransactionRead:
    now = datetime(2026, 6, 15, 10, 0, tzinfo=UTC)
    return TransactionRead(
        id=txn_id or uuid4(),
        name="Lunch",
        type="expense",
        category="food",
        from_account_id=account_id or uuid4(),
        to_account_id=None,
        jar_id=None,
        amount=25000,
        occurred_at=now,
        is_master_income=False,
        created_at=now,
        updated_at=now,
        balance_after=75000,
    )


def _sample_statement(account_id) -> AccountStatementRead:
    return AccountStatementRead(
        account=StatementAccountRead(
            id=account_id,
            name="HDFC",
            icon_key="bank",
            balance=75000,
            is_primary=True,
            is_archived=False,
        ),
        transactions=[],
        total=0,
        summary=StatementSummaryRead(inflow=0, outflow=0, net=0),
        next_cursor=None,
    )


def test_parse_time_date_lower_and_upper_bound() -> None:
    lower = _parse_time("2026-06-15", upper_bound=False)
    upper = _parse_time("2026-06-15", upper_bound=True)
    assert lower is not None and upper is not None
    assert upper - lower == timedelta(days=1)
    assert lower.tzinfo == UTC


def test_parse_time_datetime_and_invalid_values() -> None:
    aware = _parse_time("2026-06-15T10:30:00+05:30")
    assert aware == datetime(2026, 6, 15, 5, 0, tzinfo=UTC)
    assert _parse_time("2026-06-15T10:30:00") is None
    assert _parse_time("not-a-date") is None


def test_optional_parsers() -> None:
    uid = uuid4()
    assert _optional_uuid(None) is None
    assert _optional_uuid("") is None
    assert _optional_uuid("bad-uuid") is None
    assert _optional_uuid(str(uid)) == uid

    assert _optional_int(None) is None
    assert _optional_int("abc") is None
    assert _optional_int("500") == 500


def test_global_filters_clamping_and_invalid_values() -> None:
    req = MagicMock()
    req.query_params = {
        "limit": "500",
        "offset": "-5",
        "type": "invalid",
        "category": "unknown",
        "account": str(uuid4()),
    }
    filters = _global_filters(req)
    assert filters["limit"] == 100
    assert filters["offset"] == 0
    assert filters["transaction_type"] is None
    assert filters["category"] is None
    assert filters["account_id"] is not None

    req.query_params = {"limit": "0", "offset": "abc"}
    filters = _global_filters(req)
    assert filters["limit"] == 20
    assert filters["offset"] == 0

    req.query_params = {"limit": "bad"}
    assert _global_filters(req)["limit"] == 20


def test_list_transactions_forwards_filters(
    authed_client: TestClient, monkeypatch
) -> None:
    captured = {}
    mock_service = MagicMock()

    def fake_list(**kwargs):
        captured.update(kwargs)
        return TransactionListRead(transactions=[], total=0)

    mock_service.list.side_effect = fake_list
    monkeypatch.setattr(
        "backend.routers.transaction.TransactionService", lambda _s: mock_service
    )

    acc_id = uuid4()
    jar_id = uuid4()
    resp = authed_client.get(
        "/api/v1/transactions",
        params={
            "limit": "10",
            "offset": "5",
            "search": "coffee",
            "account_id": str(acc_id),
            "jar_id": str(jar_id),
            "type": "expense",
            "category": "food",
            "from_date": "2026-06-01",
            "to_date": "2026-06-30",
            "min_amount": "100",
            "max_amount": "5000",
        },
    )
    assert resp.status_code == 200
    assert resp.json() == {"transactions": [], "total": 0}
    assert captured["limit"] == 10
    assert captured["offset"] == 5
    assert captured["search"] == "coffee"
    assert captured["account_id"] == acc_id
    assert captured["jar_id"] == jar_id
    assert captured["transaction_type"] == "expense"
    assert captured["category"] == "food"
    assert captured["min_amount"] == 100
    assert captured["max_amount"] == 5000


def test_list_transactions_ignores_malformed_max_amount(
    authed_client: TestClient, monkeypatch
) -> None:
    mock_service = MagicMock()
    mock_service.list.return_value = TransactionListRead(transactions=[], total=0)
    monkeypatch.setattr(
        "backend.routers.transaction.TransactionService", lambda _s: mock_service
    )

    response = authed_client.get("/api/v1/transactions", params={"max_amount": "abc"})

    assert response.status_code == 200
    assert mock_service.list.call_args.kwargs["max_amount"] is None


def test_transaction_crud_routes(authed_client: TestClient, monkeypatch) -> None:
    txn_id = uuid4()
    acc_id = uuid4()
    sample = _sample_txn(txn_id=txn_id, account_id=acc_id)
    mock_service = MagicMock()
    mock_service.create.return_value = sample
    mock_service.get.return_value = sample
    mock_service.update.return_value = sample
    mock_service.delete.return_value = None
    monkeypatch.setattr(
        "backend.routers.transaction.TransactionService", lambda _s: mock_service
    )

    create_resp = authed_client.post(
        "/api/v1/transactions",
        json={
            "name": "Lunch",
            "type": "expense",
            "category": "food",
            "from_account_id": str(acc_id),
            "amount": 25000,
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["id"] == str(txn_id)

    get_resp = authed_client.get(f"/api/v1/transactions/{txn_id}")
    assert get_resp.status_code == 200

    patch_resp = authed_client.patch(
        f"/api/v1/transactions/{txn_id}",
        json={
            "name": "Dinner",
            "category": "food",
            "from_account_id": str(acc_id),
            "amount": 30000,
        },
    )
    assert patch_resp.status_code == 200

    del_resp = authed_client.delete(f"/api/v1/transactions/{txn_id}")
    assert del_resp.status_code == 204
    mock_service.delete.assert_called_once_with(txn_id)


def test_statement_valid_filters(authed_client: TestClient, monkeypatch) -> None:
    account_id = uuid4()
    cursor_id = uuid4()
    jar_id = uuid4()
    captured = {}
    mock_stmt = MagicMock()

    def fake_get(acc_id, **kwargs):
        captured["account_id"] = acc_id
        captured.update(kwargs)
        return _sample_statement(acc_id)

    mock_stmt.get.side_effect = fake_get
    monkeypatch.setattr(
        "backend.routers.transaction.StatementService", lambda _s: mock_stmt
    )

    resp = authed_client.get(
        f"/api/v1/accounts/{account_id}/statement",
        params={
            "limit": "25",
            "cursor": str(cursor_id),
            "search": "rent",
            "type": "expense",
            "category": "housing",
            "jar_id": str(jar_id),
            "jar_name": "Essentials",
            "min_amount": "0",
            "max_amount": "100000",
            "from_date": "2026-06-15",
            "to_date": "2026-06-15",
        },
    )
    assert resp.status_code == 200
    assert captured["account_id"] == account_id
    assert captured["cursor"] == cursor_id
    assert captured["jar_id"] == jar_id
    assert captured["min_amount"] == 0
    assert captured["max_amount"] == 100000
    assert captured["from_date"] < captured["to_date"]


def test_statement_invalid_filter_errors(
    authed_client: TestClient, monkeypatch
) -> None:
    account_id = uuid4()
    cases = [
        ({"limit": "abc"}, "INVALID_LIMIT"),
        ({"limit": "0"}, "INVALID_LIMIT"),
        ({"limit": "101"}, "INVALID_LIMIT"),
        ({"cursor": "not-uuid"}, "INVALID_CURSOR"),
        ({"type": "bad"}, "INVALID_TYPE"),
        ({"category": "bad"}, "INVALID_CATEGORY"),
        ({"jar_id": "not-uuid"}, "INVALID_JAR_ID"),
        ({"min_amount": "abc"}, "INVALID_MIN_AMOUNT"),
        ({"min_amount": "-1"}, "INVALID_MIN_AMOUNT"),
        ({"max_amount": "-5"}, "INVALID_MAX_AMOUNT"),
        ({"max_amount": "abc"}, "INVALID_MAX_AMOUNT"),
        ({"from_date": "bad"}, "INVALID_FROM_DATE"),
        ({"to_date": "bad"}, "INVALID_TO_DATE"),
        ({"from_date": "2026-07-01", "to_date": "2026-06-01"}, "INVALID_DATE_RANGE"),
    ]
    for params, expected_code in cases:
        resp = authed_client.get(
            f"/api/v1/accounts/{account_id}/statement", params=params
        )
        assert resp.status_code == 400, f"failed for {params}"
        assert resp.json()["code"] == expected_code

    mock_stmt = MagicMock()
    mock_stmt.get.side_effect = ValueError("cursor not found")
    monkeypatch.setattr(
        "backend.routers.transaction.StatementService", lambda _s: mock_stmt
    )
    resp = authed_client.get(f"/api/v1/accounts/{account_id}/statement")
    assert resp.status_code == 400
    assert resp.json()["code"] == "INVALID_CURSOR"
