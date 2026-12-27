import pytest
from argon2 import PasswordHasher

from backend.core.security import generate_session_token, verify_pin
from backend.errors.auth import InvalidPinError


@pytest.fixture
def dummy_pin_hash(monkeypatch: pytest.MonkeyPatch) -> str:
    hashed = PasswordHasher().hash("123456")
    monkeypatch.setattr("backend.core.security.APP_PIN_HASH", hashed)
    return "123456"


def test_verify_pin_valid(dummy_pin_hash: str) -> None:
    assert verify_pin(dummy_pin_hash) is None


def test_verify_pin_wrong_pin(dummy_pin_hash: str) -> None:
    with pytest.raises(InvalidPinError):
        verify_pin("999999")


@pytest.mark.parametrize("bad_pin", ["", "12345", "1234567", "abcdef", "12345a"])
def test_verify_pin_invalid_format(bad_pin: str) -> None:
    with pytest.raises(InvalidPinError):
        verify_pin(bad_pin)


def test_generate_session_token() -> None:
    t1 = generate_session_token()
    t2 = generate_session_token()
    assert isinstance(t1, str) and len(t1) > 0
    assert t1 != t2
