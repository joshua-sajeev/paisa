from contextlib import contextmanager
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.schemas.template import TemplateRead


def _sample_template(template_id=None) -> TemplateRead:
    return TemplateRead(
        id=template_id or uuid4(),
        name="Monthly Rent",
        type="expense",
        category="housing",
        from_account_id=uuid4(),
        to_account_id=None,
        jar_id=None,
        amount=1500000,
        is_archived=False,
    )


def test_template_routes(authed_client: TestClient, monkeypatch) -> None:
    tpl_id = uuid4()
    tpl = _sample_template(tpl_id)
    mock_service = MagicMock()
    mock_service.list.return_value = [tpl]
    mock_service.create.return_value = tpl
    mock_service.update.return_value = tpl
    mock_service.set_archived.return_value = tpl
    mock_service.delete.return_value = None
    monkeypatch.setattr(
        "backend.routers.template.TemplateService", lambda _s: mock_service
    )

    assert (
        authed_client.get(
            "/api/v1/templates", params={"include_archived": "true"}
        ).status_code
        == 200
    )
    assert (
        authed_client.post(
            "/api/v1/templates",
            json={
                "name": "Monthly Rent",
                "type": "expense",
                "category": "housing",
                "from_account_id": str(tpl.from_account_id),
                "amount": 1500000,
            },
        ).status_code
        == 201
    )
    assert (
        authed_client.patch(
            f"/api/v1/templates/{tpl_id}", json={"name": "Rent"}
        ).status_code
        == 200
    )
    assert authed_client.post(f"/api/v1/templates/{tpl_id}/archive").status_code == 200
    assert (
        authed_client.post(f"/api/v1/templates/{tpl_id}/unarchive").status_code == 200
    )
    assert authed_client.delete(f"/api/v1/templates/{tpl_id}").status_code == 204


def test_demo_routes(authed_client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr("backend.routers.demo.DEMO_MODE", False)
    mode_resp = authed_client.get("/api/v1/demo/mode")
    assert mode_resp.status_code == 200
    assert mode_resp.json() == {"enabled": False}

    denied = authed_client.post("/api/v1/demo/reset")
    assert denied.status_code == 403

    fake_conn = MagicMock()

    @contextmanager
    def fake_begin():
        yield fake_conn

    fake_engine = MagicMock()
    fake_engine.begin = fake_begin
    seed_mock = MagicMock()
    monkeypatch.setattr("backend.routers.demo.DEMO_MODE", True)
    monkeypatch.setattr("backend.routers.demo.engine", fake_engine)
    monkeypatch.setattr("backend.routers.demo.reset_and_seed_demo_data", seed_mock)

    reset_resp = authed_client.post("/api/v1/demo/reset")
    assert reset_resp.status_code == 200
    assert reset_resp.json() == {"message": "Demo data reset"}
    seed_mock.assert_called_once_with(fake_conn)
