from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from backend.db.session import engine
from backend.models.account import Account
from backend.models.jar import Jar
from backend.models.jar_allocation import JarAllocation
from backend.models.statement_day_balance import StatementDayBalance
from backend.models.template import Template
from backend.models.transaction import Transaction
from backend.repositories.account import AccountRepository
from backend.repositories.jar import JarRepository
from backend.repositories.jar_allocation import JarAllocationRepository
from backend.repositories.template import TemplateRepository
from backend.repositories.transaction import TransactionRepository


@pytest.fixture
def db_session():
    connection = engine.connect()
    outer_transaction = connection.begin()
    session = Session(bind=connection)
    try:
        yield session
    finally:
        session.close()
        outer_transaction.rollback()
        connection.close()


def _account(name: str, balance: int = 0) -> Account:
    return Account(name=name, balance=balance)


def _transaction(
    name: str,
    txn_type: str,
    occurred_at: datetime,
    *,
    from_account_id=None,
    to_account_id=None,
    jar_id=None,
    amount: int = 500,
) -> Transaction:
    return Transaction(
        name=name,
        type=txn_type,
        category="other",
        occurred_at=occurred_at,
        from_account_id=from_account_id,
        to_account_id=to_account_id,
        jar_id=jar_id,
        amount=amount,
    )


def test_account_repository_queries_and_updates_postgres(db_session: Session) -> None:
    repo = AccountRepository(db_session)
    suffix = uuid4().hex
    account = repo.add(_account(f" Bank {suffix} ", balance=1000))
    archived = repo.add(_account(f"Archived {suffix}"))
    archived.is_archived = True
    db_session.flush()

    assert repo.get_by_id(account.id) == account
    assert repo.get_by_name(f"bank {suffix}") == account
    assert account in repo.get_all()
    assert archived not in repo.get_all()
    assert {account, archived}.issubset(repo.get_all(include_archived=True))
    assert repo.adjust_balance(account.id, -500) is True
    assert repo.adjust_balance(account.id, -5000) is False
    assert account.balance == 500
    assert repo.has_primary() is (repo.get_primary() is not None)
    assert repo.has_transactions(account.id) is False


def test_transaction_repository_filters_and_statement_pagination_postgres(
    db_session: Session,
) -> None:
    account = AccountRepository(db_session).add(
        _account(f"Statement {uuid4().hex}", 10000)
    )
    day = datetime(2026, 6, 15, 10, tzinfo=UTC)
    incoming = _transaction(
        "Incoming income", "income", day, to_account_id=account.id, amount=300
    )
    outgoing = _transaction(
        "Groceries",
        "expense",
        day.replace(hour=11),
        from_account_id=account.id,
        amount=500,
    )
    repo = TransactionRepository(db_session)
    repo.add(incoming)
    repo.add(outgoing)

    items, total = repo.list(
        limit=10,
        offset=0,
        account_id=account.id,
        search="grocer",
        min_amount=400,
        max_amount=600,
    )
    assert total == 1
    assert [item["id"] for item in items] == [outgoing.id]
    assert items[0]["account"] == account.name

    first_page, total, cursor = repo.list_by_account(account.id, limit=1)
    assert total == 2
    assert first_page[0]["id"] == outgoing.id
    assert first_page[0]["amount"] == -500
    assert cursor == outgoing.id

    second_page, _, next_cursor = repo.list_by_account(
        account.id, limit=1, cursor=cursor
    )
    assert second_page[0]["id"] == incoming.id
    assert second_page[0]["amount"] == 300
    assert next_cursor is None

    before_range = _transaction(
        "Opening deposit",
        "income",
        datetime(2026, 5, 31, 10, tzinfo=UTC),
        to_account_id=account.id,
        amount=1000,
    )
    repo.add(before_range)
    assert AccountRepository(db_session).has_transactions(account.id) is True
    assert repo.summarize_by_account(
        account.id,
        datetime(2026, 6, 1, tzinfo=UTC),
        datetime(2026, 7, 1, tzinfo=UTC),
    ) == (1000, 300, 500)

    prior_day = StatementDayBalance(
        account_id=account.id,
        statement_date=date(2026, 5, 31),
        closing_balance=9500,
    )
    invalidated_day = StatementDayBalance(
        account_id=account.id,
        statement_date=date(2026, 6, 1),
        closing_balance=10000,
    )
    db_session.add_all([prior_day, invalidated_day])
    db_session.flush()
    repo.invalidate_statement_days(account.id, date(2026, 6, 1))
    db_session.flush()
    assert (
        repo.get_or_create_statement_day_balance(account.id, date(2026, 5, 31)) == 9500
    )
    db_session.expire_all()
    assert db_session.get(StatementDayBalance, (account.id, date(2026, 6, 1))) is None


def test_jar_template_and_allocation_repository_queries_postgres(
    db_session: Session,
) -> None:
    suffix = uuid4().hex
    account = AccountRepository(db_session).add(_account(f"Allocation {suffix}"))
    jar_repo = JarRepository(db_session)
    jar = jar_repo.add(
        Jar(name=f"Food {suffix}", allocation_type="percentage", allocation_value=50)
    )
    db_session.flush()
    assert jar_repo.get_by_id(jar.id) == jar
    assert jar_repo.get_by_name(f" food {suffix} ") == jar
    assert jar in jar_repo.get_all()

    template_repo = TemplateRepository(db_session)
    template = template_repo.create(
        Template(name=f"Lunch {suffix}", type="expense", category="food", amount=800)
    )
    assert template_repo.get_by_id(template.id) == template
    assert template_repo.exists_active_by_name(f"lunch {suffix}") is True
    assert (
        template_repo.exists_active_by_name(f"Lunch {suffix}", exclude_id=template.id)
        is False
    )
    assert template in template_repo.list()

    occurred_at = datetime(2026, 6, 15, 10, tzinfo=UTC)
    txn = TransactionRepository(db_session).add(
        _transaction(
            f"Lunch transaction {suffix}",
            "expense",
            occurred_at,
            from_account_id=account.id,
            jar_id=jar.id,
            amount=800,
        )
    )
    allocation_repo = JarAllocationRepository(db_session)
    allocation = JarAllocation(
        transaction_id=txn.id,
        jar_id=jar.id,
        allocation_type="percentage",
        amount=600,
    )
    allocation_repo.add(allocation)

    start = datetime(2026, 6, 1, tzinfo=UTC)
    end = datetime(2026, 7, 1, tzinfo=UTC)
    assert allocation_repo.sum_allocated(jar.id, start, end) == 600
    assert allocation_repo.sum_used(jar.id, start, end) == 800
    assert allocation_repo.sum_history(start, end, jar_id=jar.id) == 600
    rows, total = allocation_repo.list_history(
        search="lunch",
        jar_id=jar.id,
        allocation_type="percentage",
        from_date=start,
        to_date=end,
        min_amount=500,
        max_amount=700,
        limit=10,
        offset=0,
    )
    assert total == 1
    assert rows[0][0].id == allocation.id
    assert rows[0][1] == f"Lunch transaction {suffix}"
    assert rows[0][2] == jar.name
