from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend_python.errors.accounts import (
    AccountHasTransactionsError,
    AccountNameEmptyError,
    AccountNotFoundError,
    ArchivedAccountCannotBePrimaryError,
    CannotDeletePrimaryAccountError,
    DuplicateAccountNameError,
    InvalidAccountUpdateError,
    PrimaryAccountAlreadyExistsError,
)
from backend_python.models.account import Account as AccountModel
from backend_python.repositories.account import AccountRepository
from backend_python.schemas.account import (
    AccountCreate,
    AccountRead,
    AccountUpdate,
)


class AccountService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = AccountRepository(db)

    def list_accounts(self, include_archived: bool = False) -> list[AccountRead]:
        accounts = self.repository.get_all(include_archived=include_archived)
        return [AccountRead.model_validate(account) for account in accounts]

    def get_dashboard_accounts(self) -> list[AccountRead]:
        accounts = self.repository.get_all(include_archived=False)
        return [AccountRead.model_validate(account) for account in accounts]

    def get_account(self, account_id: UUID) -> AccountRead:
        account = self.repository.get_by_id(account_id)

        if account is None:
            raise AccountNotFoundError()

        return AccountRead.model_validate(account)

    def create_account(self, data: AccountCreate) -> AccountRead:
        name = data.name.strip()

        if not name:
            raise AccountNameEmptyError()

        self._ensure_name_available(name)

        account = AccountModel(
            name=name,
            icon_key=data.icon_key or "bank",
            balance=0,
            is_primary=not self.repository.has_primary(),
            is_archived=False,
        )

        self.repository.add(account)
        self._commit_account(account)

        return AccountRead.model_validate(account)

    def update_account(
        self,
        account_id: UUID,
        data: AccountUpdate,
    ) -> AccountRead:
        account = self.repository.get_by_id(account_id)

        if account is None:
            raise AccountNotFoundError()

        updates = data.model_dump(exclude_unset=True)

        if "name" in updates:
            name = updates["name"]

            if name is None or not name.strip():
                raise AccountNameEmptyError()

            name = name.strip()

            if not account.is_archived:
                self._ensure_name_available(name, exclude_id=account.id)

            account.name = name

        if "icon_key" in updates:
            icon_key = updates["icon_key"]

            if icon_key is None or not icon_key.strip():
                raise InvalidAccountUpdateError()

            account.icon_key = icon_key.strip()

        self._commit_account(account)

        return AccountRead.model_validate(account)

    def set_primary_account(self, account_id: UUID) -> AccountRead:
        account = self.repository.get_by_id(account_id)

        if account is None:
            raise AccountNotFoundError()

        if account.is_archived:
            raise ArchivedAccountCannotBePrimaryError()

        if account.is_primary:
            return AccountRead.model_validate(account)

        current_primary = self.repository.get_primary()

        if current_primary is not None:
            current_primary.is_primary = False
            self.repository.flush()

        account.is_primary = True
        self._commit_account(account)

        return AccountRead.model_validate(account)

    def archive_account(self, account_id: UUID) -> AccountRead:
        account = self.repository.get_by_id(account_id)

        if account is None:
            raise AccountNotFoundError()

        if account.is_primary:
            raise CannotDeletePrimaryAccountError()

        if account.is_archived:
            return AccountRead.model_validate(account)

        account.is_archived = True
        self._commit_account(account)

        return AccountRead.model_validate(account)

    def unarchive_account(self, account_id: UUID) -> AccountRead:
        account = self.repository.get_by_id(account_id)

        if account is None:
            raise AccountNotFoundError()

        if not account.is_archived:
            return AccountRead.model_validate(account)

        self._ensure_name_available(account.name, exclude_id=account.id)

        account.is_archived = False
        self._commit_account(account)

        return AccountRead.model_validate(account)

    def delete_account(self, account_id: UUID) -> None:
        account = self.repository.get_by_id(account_id)
        if account is None:
            raise AccountNotFoundError()
        if self.repository.has_transactions(account_id):
            raise AccountHasTransactionsError()
        self.repository.delete(account)
        self.db.commit()

    def _ensure_name_available(
        self,
        name: str,
        exclude_id: UUID | None = None,
    ) -> None:
        existing = self.repository.get_by_name(
            name,
            exclude_id=exclude_id,
        )

        if existing is not None:
            raise DuplicateAccountNameError()

    def _commit_account(self, account: AccountModel) -> None:
        try:
            self.db.commit()
            self.db.refresh(account)

        except IntegrityError as exc:
            self.db.rollback()

            constraint = getattr(
                getattr(exc.orig, "diag", None),
                "constraint_name",
                None,
            )

            if constraint == "uq_accounts_unarchived_name":
                raise DuplicateAccountNameError() from exc

            if constraint == "uq_accounts_single_primary":
                raise PrimaryAccountAlreadyExistsError() from exc

            raise

        except Exception:
            self.db.rollback()
            raise
