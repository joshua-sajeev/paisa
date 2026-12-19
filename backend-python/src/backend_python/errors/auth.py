class AuthError(Exception):
    """Base error for authentication and authorization failures."""


class InvalidPinError(AuthError):
    """Raised when the provided PIN is invalid or does not match."""
