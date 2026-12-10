from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.api import routes
from backend.app.auth.cognito import require_admin
from backend.app.db.session import session_dependency
from backend.app.main import app


def test_ticket_list_and_escalation_reads_preserve_pagination_contract(
    monkeypatch,
) -> None:
    now = datetime.now(UTC)
    ticket = SimpleNamespace(
        id=uuid4(),
        customer=SimpleNamespace(
            email_address="customer@example.com", display_name="Customer"
        ),
        category="billing",
        priority="high",
        state="escalated",
        processing_status="idle",
        ownership_status="human",
        resolution_type=None,
        created_at=now,
        updated_at=now,
        messages=[
            SimpleNamespace(
                subject="Need help",
                body_text="Please review this.",
                created_at=now,
            )
        ],
    )

    async def fake_admin() -> object:
        return object()

    async def fake_session():
        yield object()

    async def fake_list(_session, **kwargs):
        assert kwargs["limit"] == 1
        assert kwargs["offset"] == 2
        return [ticket], 3

    monkeypatch.setattr(routes, "list_tickets", fake_list)
    app.dependency_overrides[require_admin] = fake_admin
    app.dependency_overrides[session_dependency] = fake_session
    try:
        client = TestClient(app)
        response = client.get("/api/v1/tickets?limit=1&offset=2")
        escalation = client.get("/api/v1/escalations?limit=1&offset=2")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert response.json()["items"][0]["subject"] == "Need help"
    assert escalation.status_code == 200
    assert escalation.json()["items"][0]["state"] == "escalated"
