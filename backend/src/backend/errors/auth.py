class AuthError(Exception):
    """Base error for authentication and authorization failures."""


class InvalidPinError(AuthError):
    """Raised when the provided PIN is invalid or does not match."""


class RateLimitExceededError(AuthError):
    """Raised when login rate limit is exceeded."""


class AuthRequiredError(AuthError):
    """Raised when a required session cookie is missing."""


class InvalidSessionError(AuthError):
    """Raised when a session is invalid or expired."""
