from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.schemas.account import AccountRead


def _sample_account(account_id=None) -> AccountRead:
    return AccountRead(
        id=account_id or uuid4(),
        name="HDFC",
        icon_key="bank",
        balance=100000,
        is_primary=True,
        is_archived=False,
    )


def test_account_crud_and_lifecycle_routes(
    authed_client: TestClient, monkeypatch
) -> None:
    account_id = uuid4()
    account = _sample_account(account_id)
    mock_service = MagicMock()
    mock_service.create_account.return_value = account
    mock_service.list_accounts.return_value = [account]
    mock_service.update_account.return_value = account
    mock_service.delete_account.return_value = None
    mock_service.set_primary_account.return_value = account
    mock_service.archive_account.return_value = account
    mock_service.unarchive_account.return_value = account
    monkeypatch.setattr(
        "backend.routers.account.AccountService", lambda _s: mock_service
    )

    assert (
        authed_client.post("/api/v1/accounts", json={"name": "HDFC"}).status_code == 201
    )
    assert (
        authed_client.get(
            "/api/v1/accounts", params={"include_archived": "true"}
        ).status_code
        == 200
    )
    mock_service.list_accounts.assert_called_with(include_archived=True)

    assert (
        authed_client.patch(
            f"/api/v1/accounts/{account_id}", json={"name": "SBI"}
        ).status_code
        == 200
    )
    assert (
        authed_client.post(f"/api/v1/accounts/{account_id}/primary").status_code == 200
    )
    assert (
        authed_client.post(f"/api/v1/accounts/{account_id}/archive").status_code == 200
    )
    assert (
        authed_client.post(f"/api/v1/accounts/{account_id}/unarchive").status_code
        == 200
    )
    assert authed_client.delete(f"/api/v1/accounts/{account_id}").status_code == 204
