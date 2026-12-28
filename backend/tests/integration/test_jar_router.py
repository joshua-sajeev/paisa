from datetime import datetime
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.errors.jars import (
    InvalidDateRangeError,
    InvalidMonthError,
)
from backend.routers.jar import IST, _date, _month_range, _range
from backend.schemas.jar import JarDetailsRead, JarRead, JarSummaryRead
from backend.schemas.jar_allocation import (
    AllocationHistoryRead,
    AllocationMonthlySummaryRead,
)


def _sample_jar(jar_id=None) -> JarRead:
    return JarRead(
        id=jar_id or uuid4(),
        name="Necessities",
        icon_key="jar",
        allocation_type="percentage",
        allocation_value=50,
        is_archived=False,
        rollover=True,
    )


def _sample_summary(jar_id=None) -> JarSummaryRead:
    return JarSummaryRead(
        id=jar_id or uuid4(),
        name="Necessities",
        icon_key="jar",
        allocation_type="percentage",
        allocation_value=50,
        is_archived=False,
        rollover=True,
        carry_in=0,
        allocated_amount=50000,
        used_amount=10000,
        available_amount=40000,
        used_percentage=20.0,
        available_percentage=80.0,
    )


def _sample_details(jar_id=None) -> JarDetailsRead:
    return JarDetailsRead(
        id=jar_id or uuid4(),
        name="Necessities",
        icon_key="jar",
        allocation_type="percentage",
        allocation_value=50,
        carry_in=0,
        allocated=50000,
        used=10000,
        available=40000,
        used_percentage=20.0,
        available_percentage=80.0,
    )


def test_jar_date_and_month_helpers() -> None:
    assert _date("2026-06-15").isoformat() == "2026-06-15"
    with pytest.raises(InvalidDateRangeError):
        _date("not-a-date")
    with pytest.raises(InvalidDateRangeError):
        _date("2026-6-1")

    start, end = _range(None, None)
    assert start.day == 1
    assert end > start

    with pytest.raises(InvalidDateRangeError):
        _range("2026-06-01", None)
    with pytest.raises(InvalidDateRangeError):
        _range("2026-06-10", "2026-06-01")
    with pytest.raises(InvalidDateRangeError):
        _range("2025-01-01", "2026-06-01")

    m_start, m_end = _month_range("2026-12")
    assert m_start.year == 2026 and m_start.month == 12
    assert m_end.year == 2027 and m_end.month == 1

    with pytest.raises(InvalidMonthError):
        _month_range("bad")
    with pytest.raises(InvalidMonthError):
        _month_range("2026-6")


def test_jar_crud_and_action_routes(authed_client: TestClient, monkeypatch) -> None:
    jar_id = uuid4()
    jar = _sample_jar(jar_id)
    mock_service = MagicMock()
    mock_service.create_jar.return_value = jar
    mock_service.list_jars.return_value = [_sample_summary(jar_id)]
    mock_service.get_details.return_value = _sample_details(jar_id)
    mock_service.update_allocations.return_value = None
    mock_service.update_jar.return_value = jar
    mock_service.set_remainder_jar.return_value = jar
    monkeypatch.setattr("backend.routers.jar.JarService", lambda _s: mock_service)

    assert (
        authed_client.post(
            "/api/v1/jars", json={"name": "Necessities", "allocation_value": 50}
        ).status_code
        == 201
    )
    assert (
        authed_client.get(
            "/api/v1/jars",
            params={"start_date": "2026-06-01", "end_date": "2026-06-30"},
        ).status_code
        == 200
    )
    assert authed_client.get(f"/api/v1/jars/{jar_id}/details").status_code == 200

    empty_alloc = authed_client.patch(
        "/api/v1/jars/allocations", json={"allocations": []}
    )
    assert empty_alloc.status_code == 400

    valid_alloc = authed_client.patch(
        "/api/v1/jars/allocations",
        json={
            "allocations": [
                {
                    "id": str(jar_id),
                    "allocation_type": "percentage",
                    "allocation_value": 100,
                }
            ]
        },
    )
    assert valid_alloc.status_code == 200

    assert (
        authed_client.patch(f"/api/v1/jars/{jar_id}", json={"name": "Home"}).status_code
        == 200
    )
    assert authed_client.post(f"/api/v1/jars/{jar_id}/archive").status_code == 200
    assert authed_client.post(f"/api/v1/jars/{jar_id}/unarchive").status_code == 200
    assert (
        authed_client.post(
            f"/api/v1/jars/{jar_id}/remainder", json={"allocation_value": 20}
        ).status_code
        == 200
    )
    empty_remainder = authed_client.post(f"/api/v1/jars/{jar_id}/remainder")
    assert empty_remainder.status_code == 200
    mock_service.set_remainder_jar.assert_called_with(jar_id, None)


def test_list_allocations_validation_and_success(
    authed_client: TestClient, monkeypatch
) -> None:
    mock_service = MagicMock()
    mock_service.list_allocations.return_value = AllocationHistoryRead(
        allocations=[],
        total=0,
        limit=20,
        offset=0,
        monthly_summary=AllocationMonthlySummaryRead(
            month="2026-06",
            total_allocated=0,
        ),
    )
    monkeypatch.setattr("backend.routers.jar.JarService", lambda _s: mock_service)

    assert (
        authed_client.get(
            "/api/v1/allocations", params={"allocation_type": "invalid"}
        ).status_code
        == 400
    )
    assert (
        authed_client.get(
            "/api/v1/allocations", params={"min_amount": "500", "max_amount": "100"}
        ).status_code
        == 400
    )
    assert (
        authed_client.get(
            "/api/v1/allocations",
            params={"from_date": "2026-06-20", "to_date": "2026-06-01"},
        ).status_code
        == 400
    )

    resp = authed_client.get(
        "/api/v1/allocations",
        params={"from_date": "2026-06-01", "to_date": "2026-06-30"},
    )
    assert resp.status_code == 200
    assert mock_service.list_allocations.call_args.kwargs["month"] == "2026-06"

    cross_month_without_override = authed_client.get(
        "/api/v1/allocations",
        params={"from_date": "2026-06-25", "to_date": "2026-07-05"},
    )
    assert cross_month_without_override.status_code == 200
    assert mock_service.list_allocations.call_args.kwargs["month"] == datetime.now(
        IST
    ).strftime("%Y-%m")

    cross_month = authed_client.get(
        "/api/v1/allocations",
        params={
            "from_date": "2026-06-25",
            "to_date": "2026-07-05",
            "month": "2026-05",
        },
    )
    assert cross_month.status_code == 200
    assert mock_service.list_allocations.call_args.kwargs["month"] == "2026-05"
