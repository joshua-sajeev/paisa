class TransactionError(Exception):
    """Base exception for transaction-related errors."""


class TransactionNotFoundError(TransactionError):
    pass


class InvalidTransactionError(TransactionError):
    pass


class StatementAccountNotFoundError(TransactionError):
    pass
