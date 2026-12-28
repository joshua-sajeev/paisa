class TransactionError(Exception):
    """Base exception for transaction-related errors."""


class TransactionNotFoundError(TransactionError):
    pass


class InvalidTransactionError(TransactionError):
    pass


class InsufficientBalanceError(InvalidTransactionError):
    pass


class StatementAccountNotFoundError(TransactionError):
    pass
