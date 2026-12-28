import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from backend.schemas.template import TemplateCreate, TemplateUpdate
from backend.schemas.transaction import TransactionCategory, TransactionType
from backend.services.template import TemplateService


@pytest.fixture
def mock_db() -> MagicMock:
    return MagicMock()


@pytest.fixture
def mock_repo() -> MagicMock:
    return MagicMock()


@pytest.fixture
def service(mock_db: MagicMock, mock_repo: MagicMock) -> TemplateService:
    svc = TemplateService(db=mock_db)
    svc.repo = mock_repo
    return svc


def _fake_template(
    *,
    template_id: uuid.UUID | None = None,
    name: str = "Rent",
    tx_type: TransactionType = "expense",
    category: TransactionCategory = "housing",
    from_account_id: uuid.UUID | None = None,
    to_account_id: uuid.UUID | None = None,
    jar_id: uuid.UUID | None = None,
    amount: int | None = 15000,
    is_archived: bool = False,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=template_id or uuid.uuid4(),
        name=name,
        type=tx_type,
        category=category,
        from_account_id=from_account_id,
        to_account_id=to_account_id,
        jar_id=jar_id,
        amount=amount,
        is_archived=is_archived,
    )


@pytest.mark.parametrize("include_archived", [False, True])
def test_list_forwards_include_archived(
    service: TemplateService,
    mock_repo: MagicMock,
    include_archived: bool,
) -> None:
    t1 = _fake_template(name="Rent", is_archived=False)
    t2 = _fake_template(name="Old", is_archived=True)
    mock_repo.list.return_value = [t1, t2] if include_archived else [t1]

    result = service.list(include_archived=include_archived)

    mock_repo.list.assert_called_once_with(include_archived=include_archived)
    assert len(result) == (2 if include_archived else 1)
    assert result[0].id == t1.id


@pytest.mark.parametrize(
    ("tx_type", "needs_from", "needs_to"),
    [
        ("expense", True, False),
        ("income", False, True),
        ("transfer", True, True),
    ],
)
def test_create_happy_path(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
    tx_type: TransactionType,
    needs_from: bool,
    needs_to: bool,
) -> None:
    from_id = uuid.uuid4() if needs_from else None
    to_id = uuid.uuid4() if needs_to else None
    created = _fake_template(
        name="Monthly",
        tx_type=tx_type,
        from_account_id=from_id,
        to_account_id=to_id,
        amount=2500,
    )
    mock_repo.exists_active_by_name.return_value = False
    mock_repo.create.return_value = created

    payload = TemplateCreate(
        name="  Monthly  ",
        type=tx_type,
        category="other",
        from_account_id=from_id,
        to_account_id=to_id,
        amount=2500,
    )
    result = service.create(payload)

    assert result.id == created.id
    assert result.name == "Monthly"
    mock_repo.exists_active_by_name.assert_called_once_with("Monthly")
    mock_repo.create.assert_called_once()
    created_arg = mock_repo.create.call_args.args[0]
    assert created_arg.name == "Monthly"
    assert created_arg.type == tx_type
    assert created_arg.from_account_id == from_id
    assert created_arg.to_account_id == to_id
    assert created_arg.amount == 2500
    mock_db.commit.assert_called_once()


def test_create_allows_none_amount(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    from_id = uuid.uuid4()
    created = _fake_template(from_account_id=from_id, amount=None)
    mock_repo.exists_active_by_name.return_value = False
    mock_repo.create.return_value = created

    result = service.create(
        TemplateCreate(
            name="Groceries",
            type="expense",
            category="food",
            from_account_id=from_id,
            amount=None,
        )
    )

    assert result.amount is None
    mock_db.commit.assert_called_once()


@pytest.mark.parametrize("bad_name", ["", "   "])
def test_create_empty_name_raises_400(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
    bad_name: str,
) -> None:
    with pytest.raises(HTTPException) as exc_info:
        service.create(
            TemplateCreate(
                name=bad_name,
                type="expense",
                category="food",
                from_account_id=uuid.uuid4(),
            )
        )

    assert exc_info.value.status_code == 400
    mock_repo.create.assert_not_called()
    mock_db.commit.assert_not_called()


@pytest.mark.parametrize("bad_amount", [0, -100])
def test_create_non_positive_amount_raises_400(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
    bad_amount: int,
) -> None:
    with pytest.raises(HTTPException) as exc_info:
        service.create(
            TemplateCreate(
                name="Coffee",
                type="expense",
                category="food",
                from_account_id=uuid.uuid4(),
                amount=bad_amount,
            )
        )

    assert exc_info.value.status_code == 400
    mock_repo.create.assert_not_called()
    mock_db.commit.assert_not_called()


@pytest.mark.parametrize(
    ("tx_type", "from_id", "to_id"),
    [
        ("expense", None, None),
        ("income", None, None),
        ("transfer", None, uuid.uuid4()),
        ("transfer", uuid.uuid4(), None),
    ],
)
def test_create_missing_required_accounts_raises_400(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
    tx_type: TransactionType,
    from_id: uuid.UUID | None,
    to_id: uuid.UUID | None,
) -> None:
    with pytest.raises(HTTPException) as exc_info:
        service.create(
            TemplateCreate(
                name="Valid",
                type=tx_type,
                category="other",
                from_account_id=from_id,
                to_account_id=to_id,
            )
        )

    assert exc_info.value.status_code == 400
    mock_repo.create.assert_not_called()
    mock_db.commit.assert_not_called()


def test_create_duplicate_active_name_raises_409(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    mock_repo.exists_active_by_name.return_value = True

    with pytest.raises(HTTPException) as exc_info:
        service.create(
            TemplateCreate(
                name="Rent",
                type="expense",
                category="housing",
                from_account_id=uuid.uuid4(),
            )
        )

    assert exc_info.value.status_code == 409
    mock_repo.create.assert_not_called()
    mock_db.commit.assert_not_called()


def test_update_not_found_raises_404(
    service: TemplateService,
    mock_repo: MagicMock,
) -> None:
    mock_repo.get_by_id.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        service.update(uuid.uuid4(), TemplateUpdate(name="New"))

    assert exc_info.value.status_code == 404


def test_update_no_fields_raises_400(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    template = _fake_template()
    mock_repo.get_by_id.return_value = template

    with pytest.raises(HTTPException) as exc_info:
        service.update(template.id, TemplateUpdate())

    assert exc_info.value.status_code == 400
    mock_repo.save.assert_not_called()
    mock_db.commit.assert_not_called()


@pytest.mark.parametrize("bad_name", ["", "   "])
def test_update_empty_name_raises_400(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
    bad_name: str,
) -> None:
    template = _fake_template()
    mock_repo.get_by_id.return_value = template

    with pytest.raises(HTTPException) as exc_info:
        service.update(template.id, TemplateUpdate(name=bad_name))

    assert exc_info.value.status_code == 400
    mock_repo.save.assert_not_called()
    mock_db.commit.assert_not_called()


def test_update_active_duplicate_name_raises_409(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    template = _fake_template(is_archived=False)
    mock_repo.get_by_id.return_value = template
    mock_repo.exists_active_by_name.return_value = True

    with pytest.raises(HTTPException) as exc_info:
        service.update(template.id, TemplateUpdate(name="Existing"))

    assert exc_info.value.status_code == 409
    mock_repo.exists_active_by_name.assert_called_once_with(
        "Existing", exclude_id=template.id
    )
    mock_repo.save.assert_not_called()
    mock_db.commit.assert_not_called()


def test_update_archived_template_skips_active_name_conflict_check(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    template = _fake_template(is_archived=True)
    mock_repo.get_by_id.return_value = template
    mock_repo.save.return_value = template

    result = service.update(template.id, TemplateUpdate(name="  Renamed  "))

    mock_repo.exists_active_by_name.assert_not_called()
    assert result.name == "Renamed"
    mock_repo.save.assert_called_once_with(template)
    mock_db.commit.assert_called_once()


@pytest.mark.parametrize("bad_amount", [0, -50])
def test_update_non_positive_amount_raises_400(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
    bad_amount: int,
) -> None:
    template = _fake_template()
    mock_repo.get_by_id.return_value = template

    with pytest.raises(HTTPException) as exc_info:
        service.update(template.id, TemplateUpdate(amount=bad_amount))

    assert exc_info.value.status_code == 400
    mock_repo.save.assert_not_called()
    mock_db.commit.assert_not_called()


def test_update_allows_clearing_amount_to_none(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    template = _fake_template(amount=1000)
    mock_repo.get_by_id.return_value = template
    mock_repo.save.return_value = template

    result = service.update(template.id, TemplateUpdate(amount=None))

    assert result.amount is None
    mock_repo.save.assert_called_once_with(template)
    mock_db.commit.assert_called_once()


def test_update_happy_path(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    template = _fake_template(name="Old", amount=1000, is_archived=False)
    mock_repo.get_by_id.return_value = template
    mock_repo.exists_active_by_name.return_value = False
    mock_repo.save.return_value = template

    result = service.update(template.id, TemplateUpdate(name="  New  ", amount=2000))

    assert result.name == "New"
    assert result.amount == 2000
    mock_repo.save.assert_called_once_with(template)
    mock_db.commit.assert_called_once()


def test_set_archived_not_found_raises_404(
    service: TemplateService,
    mock_repo: MagicMock,
) -> None:
    mock_repo.get_by_id.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        service.set_archived(uuid.uuid4(), True)

    assert exc_info.value.status_code == 404


def test_set_archived_true(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    template = _fake_template(is_archived=False)
    mock_repo.get_by_id.return_value = template
    mock_repo.save.return_value = template

    result = service.set_archived(template.id, True)

    assert result.is_archived is True
    mock_repo.exists_active_by_name.assert_not_called()
    mock_repo.save.assert_called_once_with(template)
    mock_db.commit.assert_called_once()


def test_set_archived_false_conflict_raises_409(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    template = _fake_template(name="Rent", is_archived=True)
    mock_repo.get_by_id.return_value = template
    mock_repo.exists_active_by_name.return_value = True

    with pytest.raises(HTTPException) as exc_info:
        service.set_archived(template.id, False)

    assert exc_info.value.status_code == 409
    mock_repo.save.assert_not_called()
    mock_db.commit.assert_not_called()


def test_set_archived_false_happy_path(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    template = _fake_template(name="Rent", is_archived=True)
    mock_repo.get_by_id.return_value = template
    mock_repo.exists_active_by_name.return_value = False
    mock_repo.save.return_value = template

    result = service.set_archived(template.id, False)

    assert result.is_archived is False
    mock_repo.exists_active_by_name.assert_called_once_with(
        "Rent", exclude_id=template.id
    )
    mock_repo.save.assert_called_once_with(template)
    mock_db.commit.assert_called_once()


def test_delete_not_found_raises_404(
    service: TemplateService,
    mock_repo: MagicMock,
) -> None:
    mock_repo.get_by_id.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        service.delete(uuid.uuid4())

    assert exc_info.value.status_code == 404


def test_delete_happy_path(
    service: TemplateService,
    mock_db: MagicMock,
    mock_repo: MagicMock,
) -> None:
    template = _fake_template()
    mock_repo.get_by_id.return_value = template

    service.delete(template.id)

    mock_repo.delete.assert_called_once_with(template)
    mock_db.commit.assert_called_once()
