import uuid

import pytest
from pydantic import ValidationError

from backend.schemas.account import AccountCreate
from backend.schemas.jar import JarCreate, JarSetRemainder, JarUpdate
from backend.schemas.transaction import TransactionCreate


def test_account_create_valid() -> None:
    account = AccountCreate(name="SBI")
    assert account.name == "SBI"
    assert account.icon_key == "bank"


def test_account_create_missing_name() -> None:
    with pytest.raises(ValidationError):
        AccountCreate()


@pytest.mark.parametrize("bad_amount", [0, -100])
def test_transaction_create_invalid_amount(bad_amount: int) -> None:
    with pytest.raises(ValidationError):
        txn = TransactionCreate(
            name="bad_txn", type="expense", category="donation", amount=bad_amount
        )


def test_transaction_create_valid() -> None:
    acc_id = uuid.uuid4()
    jar_id = uuid.uuid4()
    txn = TransactionCreate(
        name="valid txn",
        type="income",
        category="transfer",
        from_account_id=acc_id,
        jar_id=jar_id,
        amount=1000,
        is_master_income=True,
    )
    assert txn.name == "valid txn"
    assert txn.amount == 1000
    assert txn.from_account_id == acc_id
    assert txn.jar_id == jar_id
    assert txn.is_master_income is True


def test_jar_create_valid() -> None:
    jar = JarCreate(name="Food", allocation_value=20)
    assert jar.name == "Food"
    assert jar.icon_key == "jar"
    assert jar.allocation_value == 20
    assert jar.rollover is True


@pytest.mark.parametrize("bad_value", [0, 100])
def test_jar_create_invalid_allocation_value(bad_value: int) -> None:
    with pytest.raises(ValidationError):
        JarCreate(name="Food", allocation_value=bad_value)


def test_jar_update_defaults() -> None:
    jar = JarUpdate()
    assert jar.name is None
    assert jar.icon_key is None
    assert jar.rollover is None
    assert jar.is_archived is None


@pytest.mark.parametrize("bad_value", [0, 100])
def test_jar_set_remainder_invalid(bad_value: int) -> None:
    with pytest.raises(ValidationError):
        remainder = JarSetRemainder(allocation_value=bad_value)
