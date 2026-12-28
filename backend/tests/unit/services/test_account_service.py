import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from backend.errors.accounts import (
    AccountHasTransactionsError,
    AccountNameEmptyError,
    AccountNotFoundError,
    ArchivedAccountCannotBePrimaryError,
    CannotDeletePrimaryAccountError,
    DuplicateAccountNameError,
    InvalidAccountUpdateError,
    PrimaryAccountAlreadyExistsError,
)
from backend.schemas.account import AccountCreate, AccountUpdate
from backend.services.account import AccountService


@pytest.fixture
def mock_repo() -> MagicMock:
    repo = MagicMock()
    repo.get_by_name.return_value = None
    return repo


@pytest.fixture
def service(mock_repo: MagicMock) -> AccountService:
    svc = AccountService(db=MagicMock())
    svc.repository = mock_repo
    return svc


def _fake_account(
    *,
    name: str = "SBI",
    is_primary: bool = False,
    is_archived: bool = False,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid.uuid4(),
        name=name,
        icon_key="bank",
        balance=0,
        rollover=True,
        is_primary=is_primary,
        is_archived=is_archived,
    )


def test_list_accounts(service: AccountService, mock_repo: MagicMock) -> None:
    mock_repo.get_all.return_value = [_fake_account(name="SBI")]
    result = service.list_accounts(include_archived=True)
    mock_repo.get_all.assert_called_once_with(include_archived=True)
    assert len(result) == 1
    assert result[0].name == "SBI"


def test_get_account_not_found(service: AccountService, mock_repo: MagicMock) -> None:
    mock_repo.get_by_id.return_value = None
    with pytest.raises(AccountNotFoundError):
        service.get_account(uuid.uuid4())


@pytest.mark.parametrize(
    "name,existing,expected_error",
    [
        ("   ", None, AccountNameEmptyError),
        ("SBI", SimpleNamespace(id=uuid.uuid4()), DuplicateAccountNameError),
    ],
    ids=["empty_name", "duplicate_name"],
)
def test_create_account_errors(
    service: AccountService,
    mock_repo: MagicMock,
    name: str,
    existing: SimpleNamespace | None,
    expected_error: type[Exception],
) -> None:
    mock_repo.get_by_name.return_value = existing
    with pytest.raises(expected_error):
        service.create_account(AccountCreate(name=name))


def test_create_account_success(service: AccountService, mock_repo: MagicMock) -> None:
    mock_repo.has_primary.return_value = False
    mock_repo.add.side_effect = lambda acc: setattr(acc, "id", uuid.uuid4())
    result = service.create_account(AccountCreate(name="SBI"))
    assert result.name == "SBI"
    assert result.is_primary is True


def test_update_account_success(service: AccountService, mock_repo: MagicMock) -> None:
    acc = _fake_account(name="SBI")
    mock_repo.get_by_id.return_value = acc
    result = service.update_account(acc.id, AccountUpdate(name="HDFC"))
    assert result.name == "HDFC"


def test_set_primary_account_archived_raises(
    service: AccountService, mock_repo: MagicMock
) -> None:
    acc = _fake_account(is_archived=True)
    mock_repo.get_by_id.return_value = acc
    with pytest.raises(ArchivedAccountCannotBePrimaryError):
        service.set_primary_account(acc.id)


def test_set_primary_account_success(
    service: AccountService, mock_repo: MagicMock
) -> None:
    old_primary = _fake_account(name="Old", is_primary=True)
    new_primary = _fake_account(name="New", is_primary=False)
    mock_repo.get_by_id.return_value = new_primary
    mock_repo.get_primary.return_value = old_primary
    result = service.set_primary_account(new_primary.id)
    assert result.is_primary is True
    assert old_primary.is_primary is False


def test_archive_primary_account_raises(
    service: AccountService, mock_repo: MagicMock
) -> None:
    acc = _fake_account(is_primary=True)
    mock_repo.get_by_id.return_value = acc
    with pytest.raises(CannotDeletePrimaryAccountError):
        service.archive_account(acc.id)


def test_archive_and_unarchive_account(
    service: AccountService, mock_repo: MagicMock
) -> None:
    acc = _fake_account(is_primary=False, is_archived=False)
    mock_repo.get_by_id.return_value = acc
    assert service.archive_account(acc.id).is_archived is True
    assert service.unarchive_account(acc.id).is_archived is False


def test_delete_account_with_transactions_raises(
    service: AccountService, mock_repo: MagicMock
) -> None:
    acc = _fake_account()
    mock_repo.get_by_id.return_value = acc
    mock_repo.has_transactions.return_value = True
    with pytest.raises(AccountHasTransactionsError):
        service.delete_account(acc.id)


def test_delete_account_success(service: AccountService, mock_repo: MagicMock) -> None:
    acc = _fake_account()
    mock_repo.get_by_id.return_value = acc
    mock_repo.has_transactions.return_value = False
    service.delete_account(acc.id)
    mock_repo.delete.assert_called_once_with(acc)


def test_get_dashboard_accounts(service: AccountService, mock_repo: MagicMock) -> None:
    mock_repo.get_all.return_value = [_fake_account(name="HDFC")]
    result = service.get_dashboard_accounts()
    mock_repo.get_all.assert_called_once_with(include_archived=False)
    assert len(result) == 1
    assert result[0].name == "HDFC"


def test_get_account_success(service: AccountService, mock_repo: MagicMock) -> None:
    acc = _fake_account(name="SBI")
    mock_repo.get_by_id.return_value = acc
    result = service.get_account(acc.id)
    assert result.id == acc.id
    assert result.name == "SBI"


def test_update_account_not_found(
    service: AccountService, mock_repo: MagicMock
) -> None:
    mock_repo.get_by_id.return_value = None
    with pytest.raises(AccountNotFoundError):
        service.update_account(uuid.uuid4(), AccountUpdate(name="HDFC"))


def test_update_account_empty_name_raises(
    service: AccountService, mock_repo: MagicMock
) -> None:
    acc = _fake_account(name="SBI")
    mock_repo.get_by_id.return_value = acc
    with pytest.raises(AccountNameEmptyError):
        service.update_account(acc.id, AccountUpdate(name="   "))


def test_update_account_icon_key_valid_and_invalid(
    service: AccountService, mock_repo: MagicMock
) -> None:
    acc = _fake_account(name="SBI")
    mock_repo.get_by_id.return_value = acc
    result = service.update_account(acc.id, AccountUpdate(icon_key="  wallet  "))
    assert result.icon_key == "wallet"

    with pytest.raises(InvalidAccountUpdateError):
        service.update_account(acc.id, AccountUpdate(icon_key="   "))


def test_set_primary_account_not_found_and_already_primary(
    service: AccountService, mock_repo: MagicMock
) -> None:
    mock_repo.get_by_id.return_value = None
    with pytest.raises(AccountNotFoundError):
        service.set_primary_account(uuid.uuid4())

    acc = _fake_account(is_primary=True)
    mock_repo.get_by_id.return_value = acc
    result = service.set_primary_account(acc.id)
    assert result.is_primary is True
    mock_repo.get_primary.assert_not_called()


def test_archive_account_not_found_and_already_archived(
    service: AccountService, mock_repo: MagicMock
) -> None:
    mock_repo.get_by_id.return_value = None
    with pytest.raises(AccountNotFoundError):
        service.archive_account(uuid.uuid4())

    acc = _fake_account(is_primary=False, is_archived=True)
    mock_repo.get_by_id.return_value = acc
    result = service.archive_account(acc.id)
    assert result.is_archived is True
    service.db.commit.assert_not_called()


def test_unarchive_account_not_found_and_already_active(
    service: AccountService, mock_repo: MagicMock
) -> None:
    mock_repo.get_by_id.return_value = None
    with pytest.raises(AccountNotFoundError):
        service.unarchive_account(uuid.uuid4())

    acc = _fake_account(is_primary=False, is_archived=False)
    mock_repo.get_by_id.return_value = acc
    result = service.unarchive_account(acc.id)
    assert result.is_archived is False
    service.db.commit.assert_not_called()


def test_delete_account_not_found(
    service: AccountService, mock_repo: MagicMock
) -> None:
    mock_repo.get_by_id.return_value = None
    with pytest.raises(AccountNotFoundError):
        service.delete_account(uuid.uuid4())


@pytest.mark.parametrize(
    "constraint,expected_error",
    [
        ("uq_accounts_unarchived_name", DuplicateAccountNameError),
        ("uq_accounts_single_primary", PrimaryAccountAlreadyExistsError),
        ("other_constraint", IntegrityError),
    ],
    ids=["duplicate_name_constraint", "single_primary_constraint", "other_integrity"],
)
def test_commit_account_integrity_errors(
    service: AccountService,
    constraint: str,
    expected_error: type[Exception],
) -> None:
    orig = SimpleNamespace(diag=SimpleNamespace(constraint_name=constraint))
    service.db.commit.side_effect = IntegrityError("stmt", {}, orig)
    acc = _fake_account()
    with pytest.raises(expected_error):
        service._commit_account(acc)
    service.db.rollback.assert_called_once()


def test_commit_account_generic_error_rolls_back(service: AccountService) -> None:
    service.db.commit.side_effect = RuntimeError("db down")
    acc = _fake_account()
    with pytest.raises(RuntimeError, match="db down"):
        service._commit_account(acc)
    service.db.rollback.assert_called_once()
