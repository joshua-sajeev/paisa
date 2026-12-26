import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from backend_python.core.config import APP_PIN_HASH
from backend_python.errors.auth import InvalidPinError

_ph = PasswordHasher()


def verify_pin(pin: str) -> None:
    if len(pin) != 6 or not pin.isdigit():
        raise InvalidPinError("Invalid PIN")
    try:
        _ph.verify(APP_PIN_HASH, pin)
    except VerifyMismatchError as exc:
        raise InvalidPinError("Invalid PIN") from exc


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)
