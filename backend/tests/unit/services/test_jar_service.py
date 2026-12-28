import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from backend.errors.jars import (
    DuplicateJarNameError,
    EmptyAllocationConfigurationError,
    InvalidAllocationTypeError,
    InvalidAllocationValueError,
    InvalidJarUpdateError,
    JarHasRemainingBalanceError,
    JarNameEmptyError,
    JarNotFoundError,
    MissingRemainderJarError,
    MultipleRemainderJarsError,
    PercentageAllocationExceededError,
)
from backend.schemas.jar import JarAllocationRuleItem, JarCreate, JarUpdate
from backend.services.jar import JarService


@pytest.fixture
def mock_repo() -> MagicMock:
    repo = MagicMock()
    repo.get_by_name.return_value = None
    return repo


@pytest.fixture
def service(mock_repo: MagicMock) -> JarService:
    svc = JarService(db=MagicMock())
    svc.repository = mock_repo
    return svc


def _fake_jar(
    *,
    name: str = "Necessities",
    allocation_type: str = "remainder",
    allocation_value: int = 0,
    is_archived: bool = False,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid.uuid4(),
        name=name,
        icon_key="jar",
        allocation_type=allocation_type,
        allocation_value=allocation_value,
        is_archived=is_archived,
        rollover=True,
    )


def test_list_jars(service: JarService, mock_repo: MagicMock) -> None:
    mock_repo.get_all.return_value = [_fake_jar()]
    alloc_repo = MagicMock()
    alloc_repo.sum_allocated.return_value = 1000
    alloc_repo.sum_used.return_value = 400
    service.allocation_repository = alloc_repo

    start = datetime(2026, 12, 1, tzinfo=UTC)
    end = datetime(2026, 12, 31, tzinfo=UTC)
    result = service.list_jars(start, end)

    assert len(result) == 1
    assert result[0].name == "Necessities"
    assert result[0].allocated_amount == 1000
    assert result[0].used_amount == 400


@pytest.mark.parametrize(
    "name,existing,expected_error",
    [
        ("   ", None, JarNameEmptyError),
        ("Necessities", SimpleNamespace(id=uuid.uuid4()), DuplicateJarNameError),
    ],
    ids=["empty_name", "duplicate_name"],
)
def test_create_jar_errors(
    service: JarService,
    mock_repo: MagicMock,
    name: str,
    existing: SimpleNamespace | None,
    expected_error: type[Exception],
) -> None:
    mock_repo.get_by_name.return_value = existing
    with pytest.raises(expected_error):
        service.create_jar(JarCreate(name=name))


def test_create_jar_success(service: JarService, mock_repo: MagicMock) -> None:
    mock_repo.get_remainder.return_value = None
    mock_repo.add.side_effect = lambda jar: (
        setattr(jar, "id", uuid.uuid4()),
        setattr(jar, "is_archived", False),
    )
    result = service.create_jar(JarCreate(name="Necessities"))
    assert result.name == "Necessities"
    assert result.allocation_type == "remainder"


def test_get_details_not_found(service: JarService, mock_repo: MagicMock) -> None:
    mock_repo.get_by_id.return_value = None
    start = datetime(2026, 12, 1, tzinfo=UTC)
    end = datetime(2026, 12, 31, tzinfo=UTC)
    with pytest.raises(JarNotFoundError):
        service.get_details(uuid.uuid4(), start, end)


def test_update_jar_success(service: JarService, mock_repo: MagicMock) -> None:
    jar = _fake_jar(name="Food")
    mock_repo.get_by_id.return_value = jar
    mock_repo.get_all.return_value = [jar]
    result = service.update_jar(jar.id, JarUpdate(name="Groceries"))
    assert result.name == "Groceries"


def test_archive_jar_with_remaining_balance_raises(
    service: JarService, mock_repo: MagicMock
) -> None:
    jar = _fake_jar(name="Food")
    mock_repo.get_by_id.return_value = jar
    mock_repo.get_all.return_value = [jar]
    service.allocation_repository = MagicMock()
    service.allocation_repository.sum_allocated.return_value = 500
    service.allocation_repository.sum_used.return_value = 100
    with pytest.raises(JarHasRemainingBalanceError):
        service.update_jar(jar.id, JarUpdate(is_archived=True))


def test_set_remainder_jar(service: JarService, mock_repo: MagicMock) -> None:
    old_rem = _fake_jar(name="Old", allocation_type="remainder", allocation_value=50)
    new_jar = _fake_jar(name="New", allocation_type="percentage", allocation_value=20)
    mock_repo.get_by_id.return_value = new_jar
    mock_repo.get_all.return_value = [old_rem, new_jar]
    result = service.set_remainder_jar(new_jar.id, 30)
    assert result.allocation_type == "remainder"
    assert old_rem.allocation_type == "percentage"


@pytest.mark.parametrize(
    "rules,expected_error",
    [
        ([], EmptyAllocationConfigurationError),
        ([("fixed", 50)], InvalidAllocationTypeError),
        ([("percentage", 0)], InvalidAllocationValueError),
        ([("percentage", 50)], MissingRemainderJarError),
        ([("remainder", 0), ("remainder", 0)], MultipleRemainderJarsError),
        (
            [("percentage", 60), ("percentage", 40), ("remainder", 0)],
            PercentageAllocationExceededError,
        ),
    ],
    ids=[
        "empty",
        "bad_type",
        "bad_value",
        "missing_remainder",
        "multiple_remainder",
        "exceeded_100",
    ],
)
def test_update_allocations_errors(
    service: JarService,
    mock_repo: MagicMock,
    rules: list[tuple[str, int]],
    expected_error: type[Exception],
) -> None:
    jars = [_fake_jar(name=f"J{i}") for i in range(len(rules))]
    mock_repo.get_all.return_value = jars
    updates = [
        JarAllocationRuleItem(id=j.id, allocation_type=t, allocation_value=v)
        for j, (t, v) in zip(jars, rules)
    ]
    with pytest.raises(expected_error):
        service.update_allocations(updates)


def test_calculate_income_allocations(
    service: JarService, mock_repo: MagicMock
) -> None:
    j1 = _fake_jar(name="Save", allocation_type="percentage", allocation_value=30)
    j2 = _fake_jar(name="Spend", allocation_type="remainder", allocation_value=0)
    mock_repo.get_all.return_value = [j1, j2]
    allocs = service.calculate_income_allocations([j1, j2], 1000)  # type: ignore[arg-type]
    by_id = dict(allocs)
    assert by_id[j1.id] == 300
    assert by_id[j2.id] == 700


def test_update_jar_empty_raises(service: JarService, mock_repo: MagicMock) -> None:
    jar = _fake_jar(name="Food")
    mock_repo.get_by_id.return_value = jar
    with pytest.raises(InvalidJarUpdateError):
        service.update_jar(jar.id, JarUpdate())


def test_create_jar_first_and_additional_validation(
    service: JarService, mock_repo: MagicMock
) -> None:
    mock_repo.get_all.return_value = []
    with pytest.raises(InvalidAllocationValueError):
        service.create_jar(JarCreate(name="First", allocation_value=20))

    existing = _fake_jar(name="First", allocation_type="remainder", allocation_value=0)
    mock_repo.get_all.return_value = [existing]
    with pytest.raises(InvalidAllocationValueError):
        service.create_jar(JarCreate(name="Second"))

    mock_repo.add.side_effect = lambda jar: (
        setattr(jar, "id", uuid.uuid4()),
        setattr(jar, "is_archived", False),
    )
    created = service.create_jar(JarCreate(name="Second", allocation_value=25))
    assert created.allocation_type == "percentage"
    assert created.allocation_value == 25


def test_get_details_success(service: JarService, mock_repo: MagicMock) -> None:
    jar = _fake_jar(name="Necessities")
    mock_repo.get_by_id.return_value = jar
    mock_repo.get_all.return_value = [jar]
    alloc_repo = MagicMock()
    alloc_repo.sum_allocated.return_value = 1000
    alloc_repo.sum_used.return_value = 250
    service.allocation_repository = alloc_repo

    start = datetime(2026, 12, 1, tzinfo=UTC)
    end = datetime(2026, 12, 31, tzinfo=UTC)
    details = service.get_details(jar.id, start, end)
    assert details.id == jar.id
    assert details.allocated == 1000
    assert details.used == 250


def test_update_jar_fields_and_errors(
    service: JarService, mock_repo: MagicMock
) -> None:
    mock_repo.get_by_id.return_value = None
    with pytest.raises(JarNotFoundError):
        service.update_jar(uuid.uuid4(), JarUpdate(name="New"))

    jar = _fake_jar(name="Food")
    mock_repo.get_by_id.return_value = jar
    mock_repo.get_all.return_value = [jar]

    with pytest.raises(JarNameEmptyError):
        service.update_jar(jar.id, JarUpdate(name="   "))

    with pytest.raises(InvalidJarUpdateError):
        service.update_jar(jar.id, JarUpdate(icon_key="   "))

    updated = service.update_jar(jar.id, JarUpdate(icon_key="  cart  ", rollover=False))
    assert updated.icon_key == "cart"
    assert updated.rollover is False


def test_update_jar_archive_and_unarchive_zero_balance(
    service: JarService, mock_repo: MagicMock
) -> None:
    remainder = _fake_jar(name="Main", allocation_type="remainder", allocation_value=0)
    temp = _fake_jar(name="Temp", allocation_type="percentage", allocation_value=10)
    mock_repo.get_by_id.return_value = temp
    mock_repo.get_all.return_value = [remainder, temp]
    alloc_repo = MagicMock()
    alloc_repo.sum_allocated.return_value = 0
    alloc_repo.sum_used.return_value = 0
    service.allocation_repository = alloc_repo

    archived = service.update_jar(temp.id, JarUpdate(is_archived=True))
    assert archived.is_archived is True

    unarchived = service.update_jar(temp.id, JarUpdate(is_archived=False))
    assert unarchived.is_archived is False


def test_set_remainder_jar_edge_cases(
    service: JarService, mock_repo: MagicMock
) -> None:
    archived = _fake_jar(name="Old", is_archived=True)
    mock_repo.get_by_id.return_value = archived
    with pytest.raises(InvalidJarUpdateError):
        service.set_remainder_jar(archived.id, 20)

    already_rem = _fake_jar(name="Rem", allocation_type="remainder", allocation_value=0)
    mock_repo.get_by_id.return_value = already_rem
    result = service.set_remainder_jar(already_rem.id)
    assert result.allocation_type == "remainder"
    mock_repo.get_all.assert_not_called()

    pct = _fake_jar(name="Pct", allocation_type="percentage", allocation_value=20)
    mock_repo.get_by_id.return_value = pct
    with pytest.raises(InvalidAllocationValueError):
        service.set_remainder_jar(pct.id)

    mock_repo.get_all.return_value = [pct]
    with pytest.raises(MissingRemainderJarError):
        service.set_remainder_jar(pct.id, 30)

    rem = _fake_jar(name="Rem2", allocation_type="remainder", allocation_value=0)
    mock_repo.get_all.return_value = [rem, pct]
    service.db.flush.side_effect = RuntimeError("flush failed")
    with pytest.raises(RuntimeError, match="flush failed"):
        service.set_remainder_jar(pct.id, 30)
    service.db.rollback.assert_called_once()


def test_update_allocations_duplicate_not_found_and_success(
    service: JarService, mock_repo: MagicMock
) -> None:
    j1 = _fake_jar(name="Save", allocation_type="percentage", allocation_value=30)
    j2 = _fake_jar(name="Spend", allocation_type="remainder", allocation_value=0)
    mock_repo.get_all.return_value = [j1, j2]

    with pytest.raises(InvalidJarUpdateError):
        service.update_allocations(
            [
                JarAllocationRuleItem(
                    id=j1.id, allocation_type="percentage", allocation_value=40
                ),
                JarAllocationRuleItem(
                    id=j1.id, allocation_type="percentage", allocation_value=50
                ),
            ]
        )

    with pytest.raises(JarNotFoundError):
        service.update_allocations(
            [
                JarAllocationRuleItem(
                    id=uuid.uuid4(), allocation_type="percentage", allocation_value=40
                )
            ]
        )

    service.update_allocations(
        [
            JarAllocationRuleItem(
                id=j1.id, allocation_type="percentage", allocation_value=40
            ),
            JarAllocationRuleItem(
                id=j2.id, allocation_type="remainder", allocation_value=0
            ),
        ]
    )
    assert j1.allocation_value == 40
    assert j2.allocation_type == "remainder"


def test_allocate_income_and_negative_amount(
    service: JarService, mock_repo: MagicMock
) -> None:
    j1 = _fake_jar(name="Save", allocation_type="percentage", allocation_value=30)
    j2 = _fake_jar(name="Spend", allocation_type="remainder", allocation_value=0)
    mock_repo.get_all.return_value = [j1, j2]

    with pytest.raises(InvalidAllocationValueError):
        service.calculate_income_allocations([j1, j2], -1)  # type: ignore[arg-type]

    tx_id = uuid.uuid4()
    allocations = service.allocate_income(tx_id, 1001)
    assert allocations[j1.id] == 300
    assert allocations[j2.id] == 701
    service.db.add_all.assert_called_once()
    service.db.flush.assert_called_once()


def test_list_allocations(service: JarService) -> None:
    now = datetime(2026, 12, 15, tzinfo=UTC)
    alloc_obj = SimpleNamespace(
        id=uuid.uuid4(),
        transaction_id=uuid.uuid4(),
        jar_id=uuid.uuid4(),
        amount=500,
        created_at=now,
    )
    alloc_repo = MagicMock()
    alloc_repo.list_history.return_value = (
        [(alloc_obj, "Salary", "Necessities", now, "remainder")],
        1,
    )
    alloc_repo.sum_history.side_effect = [1500, 500]
    service.allocation_repository = alloc_repo

    result = service.list_allocations(
        month="2026-12",
        month_start=datetime(2026, 12, 1, tzinfo=UTC),
        month_end=datetime(2026, 12, 31, tzinfo=UTC),
        search=None,
        jar_id=alloc_obj.jar_id,
        allocation_type=None,
        from_date=None,
        to_date=None,
        min_amount=None,
        max_amount=None,
        limit=20,
        offset=0,
    )
    assert result.total == 1
    assert result.allocations[0].transaction_name == "Salary"
    assert result.monthly_summary.total_allocated == 1500
    assert result.monthly_summary.jar_total_allocated == 500


def test_validate_rule_remainder_nonzero_raises() -> None:
    with pytest.raises(InvalidAllocationValueError):
        JarService._validate_rule("remainder", 10)


@pytest.mark.parametrize(
    "constraint,expected_error",
    [
        ("uq_active_jar_name", DuplicateJarNameError),
        ("uq_active_remainder_jar", MultipleRemainderJarsError),
        ("other_constraint", IntegrityError),
    ],
    ids=[
        "duplicate_name_constraint",
        "multiple_remainder_constraint",
        "other_integrity",
    ],
)
def test_commit_integrity_errors(
    service: JarService,
    constraint: str,
    expected_error: type[Exception],
) -> None:
    orig = SimpleNamespace(diag=SimpleNamespace(constraint_name=constraint))
    service.db.commit.side_effect = IntegrityError("stmt", {}, orig)
    with pytest.raises(expected_error):
        service._commit(_fake_jar())  # type: ignore[arg-type]
    service.db.rollback.assert_called_once()


def test_commit_generic_error_rolls_back(service: JarService) -> None:
    service.db.commit.side_effect = RuntimeError("db error")
    with pytest.raises(RuntimeError, match="db error"):
        service._commit(_fake_jar())  # type: ignore[arg-type]
    service.db.rollback.assert_called_once()
