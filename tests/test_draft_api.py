from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.api import routes
from backend.app.auth.cognito import require_admin
from backend.app.db.session import session_dependency
from backend.app.drafts.service import _ticket_prompt_inputs
from backend.app.main import app


def _draft(ticket_id):
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        ticket_id=ticket_id,
        created_by_type="AI",
        created_by_admin_id=None,
        body_text="Here are the documented steps.",
        source_reference_ids=["chunk-1"],
        evidence_json=[{"chunk_id": "chunk-1", "snippet": "steps"}],
        draft_status="draft",
        version=1,
        created_at=now,
        updated_at=now,
        warnings_json=[],
    )


def test_draft_generation_route_returns_grounded_draft(monkeypatch) -> None:
    ticket_id = uuid4()
    draft = _draft(ticket_id)

    async def fake_admin():
        return SimpleNamespace(subject="admin-sub")

    async def fake_session():
        yield object()

    async def fake_generate(*_args, **_kwargs):
        return draft

    monkeypatch.setattr(routes, "generate_ticket_draft", fake_generate)
    app.dependency_overrides[require_admin] = fake_admin
    app.dependency_overrides[session_dependency] = fake_session
    try:
        response = TestClient(app).post(
            f"/api/v1/tickets/{ticket_id}/drafts",
            json={"intent": "answer the customer"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["ticket_id"] == str(ticket_id)
    assert response.json()["source_reference_ids"] == ["chunk-1"]


def test_reply_route_is_protected() -> None:
    response = TestClient(app).post(
        f"/api/v1/tickets/{uuid4()}/replies",
        json={
            "final_body": "Thanks",
            "idempotency_key": "reply-test-123",
        },
    )
    assert response.status_code == 401


class _ExpiringMessage:
    def __init__(self) -> None:
        self.direction = "inbound"
        self.created_at = 1
        self._expired = False

    @property
    def subject(self) -> str:
        if self._expired:
            raise AssertionError("subject was read after rollback")
        return "How does pricing work?"

    @property
    def body_text(self) -> str:
        if self._expired:
            raise AssertionError("body was read after rollback")
        return "Please explain the plans."


class _ExpiringSession:
    def __init__(self, ticket: object, message: _ExpiringMessage) -> None:
        self.ticket = ticket
        self.message = message

    async def scalar(self, _statement: object) -> object:
        return self.ticket

    async def rollback(self) -> None:
        self.message._expired = True


@pytest.mark.asyncio
async def test_ticket_prompt_inputs_capture_message_before_rollback() -> None:
    message = _ExpiringMessage()
    ticket = SimpleNamespace(
        id=uuid4(),
        state="new",
        messages=[message],
    )

    result = await _ticket_prompt_inputs(_ExpiringSession(ticket, message), ticket.id)

    assert result == (ticket.id, "How does pricing work?", "Please explain the plans.")
