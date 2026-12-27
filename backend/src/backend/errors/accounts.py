class AccountError(Exception):
    """Base exception for account-related errors."""


class AccountNotFoundError(AccountError):
    def __init__(self, message: str = "Account not found"):
        super().__init__(message)


class AccountNameEmptyError(AccountError):
    def __init__(self, message: str = "Account name cannot be empty"):
        super().__init__(message)


class DuplicateAccountNameError(AccountError):
    def __init__(self, message: str = "An account with this name already exists"):
        super().__init__(message)


class AccountNonZeroBalanceError(AccountError):
    def __init__(
        self, message: str = "Cannot delete an account with a non-zero balance"
    ):
        super().__init__(message)


class AccountHasTransactionsError(AccountError):
    def __init__(
        self,
        message: str = "Cannot delete an account that has transactions or templates",
    ):
        super().__init__(message)


class ArchivedAccountCannotBePrimaryError(AccountError):
    def __init__(self, message: str = "An archived account cannot be set as primary"):
        super().__init__(message)


class CannotDeletePrimaryAccountError(AccountError):
    def __init__(
        self,
        message: str = "Cannot delete the primary account while other accounts exist",
    ):
        super().__init__(message)


class PrimaryAccountAlreadyExistsError(AccountError):
    def __init__(self, message: str = "Another primary account already exists"):
        super().__init__(message)


class InvalidAccountUpdateError(AccountError):
    def __init__(self, message: str = "Invalid account update"):
        super().__init__(message)


class PrimaryAccountRequiredError(AccountError):
    def __init__(self, message: str = "At least one primary account is required"):
        super().__init__(message)
