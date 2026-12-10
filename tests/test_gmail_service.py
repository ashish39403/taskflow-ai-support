from types import SimpleNamespace

import pytest

from backend.app.gmail.models import GmailMessage
from backend.app.gmail.service import sync_mailbox
from backend.app.gmail.sync import GmailCursorInvalid, GmailSyncPage


@pytest.mark.asyncio
async def test_sync_mailbox_recovers_from_invalid_cursor(monkeypatch: pytest.MonkeyPatch) -> None:
    state = SimpleNamespace(history_id="expired", mailbox_key="support")
    message = GmailMessage(
        message_id="m-1",
        thread_id="t-1",
        sender_address="customer@example.com",
        subject="Help",
        body="Hello",
    )
    full_page = GmailSyncPage(messages=(message,), next_history_id="h-new")
    statuses: list[str] = []

    async def fake_load(*_: object, **__: object) -> SimpleNamespace:
        return state

    async def fake_failure(*_: object, status: str, **__: object) -> None:
        statuses.append(status)

    async def fake_success(*_: object, **__: object) -> None:
        statuses.append("ready")

    async def fake_ingest(*_: object, **__: object) -> SimpleNamespace:
        return SimpleNamespace(status="ingested")

    def fake_history(*_: object, **__: object) -> GmailSyncPage:
        raise GmailCursorInvalid("expired")

    monkeypatch.setattr("backend.app.gmail.service.load_or_create_sync_state", fake_load)
    monkeypatch.setattr("backend.app.gmail.service.mark_sync_failure", fake_failure)
    monkeypatch.setattr("backend.app.gmail.service.mark_sync_success", fake_success)
    monkeypatch.setattr("backend.app.gmail.service.ingest_inbound_message", fake_ingest)
    monkeypatch.setattr("backend.app.gmail.service.sync_history", fake_history)
    monkeypatch.setattr("backend.app.gmail.service.sync_full_mailbox", lambda *_: full_page)

    result = await sync_mailbox(
        object(),
        object(),
        support_address="support@example.com",
    )

    assert result.recovered_cursor is True
    assert result.used_full_sync is True
    assert result.messages_ingested == 1
    assert statuses == ["cursor_invalid", "ready"]
