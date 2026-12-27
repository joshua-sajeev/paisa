import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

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
