from uuid import UUID, uuid4

import pytest

from backend.app.config import Settings
from backend.app.db.models import EmailDeliveryAttempt, EmailMessage
from backend.app.email_delivery.service import (
    create_delivery_attempt,
    deliver_with_gmail,
    mark_delivery_started,
    reconcile_delivery_attempt,
    record_delivery_result,
)
from backend.app.email_delivery.workflow import PreparedReply, execute_prepared_reply


class FakeSession:
    def __init__(self) -> None:
        self.objects: dict[tuple[type[object], UUID], object] = {}
        self.pending: list[object] = []
        self.existing_attempt: EmailDeliveryAttempt | None = None

    async def scalar(self, _statement: object) -> EmailDeliveryAttempt | None:
        return self.existing_attempt

    def add(self, value: object) -> None:
        self.pending.append(value)
        self._store(value)

    async def flush(self) -> None:
        for value in self.pending:
            if getattr(value, "id", None) is None and isinstance(
                value, (EmailDeliveryAttempt, EmailMessage)
            ):
                value.id = uuid4()
            self._store(value)

    async def commit(self) -> None:
        return None

    async def get(
        self,
        model: type[object],
        object_id: UUID,
        **_kwargs: object,
    ) -> object | None:
        return self.objects.get((model, object_id))

    def _store(self, value: object) -> None:
        object_id = getattr(value, "id", None)
        if object_id is not None:
            self.objects[(type(value), object_id)] = value


@pytest.mark.asyncio
async def test_delivery_attempt_is_idempotent_and_ambiguous_until_reconciled() -> None:
    session = FakeSession()
    ticket_id = uuid4()

    created = await create_delivery_attempt(
        session,
        ticket_id=ticket_id,
        gmail_thread_id="thread-1",
        sender_address="support@example.com",
        recipient_address="customer@example.com",
        subject="Re: Help",
        body_text="We are checking this.",
        idempotency_key="ticket-1:reply-1",
    )

    assert created.status == "created"
    attempt_id = UUID(created.attempt_id)
    started = await mark_delivery_started(session, attempt_id)
    assert started is not None
    assert started.status == "sending"

    ambiguous = await record_delivery_result(
        session,
        attempt_id,
        status="ambiguous",
        error_code="TIMEOUT",
        error_summary="Provider response was not received.",
    )
    assert ambiguous is not None
    assert ambiguous.status == "ambiguous"

    reconciled = await reconcile_delivery_attempt(
        session,
        attempt_id,
        provider_message_id="gmail-msg-1",
    )
    assert reconciled is not None
    assert reconciled.status == "sent"


@pytest.mark.asyncio
async def test_delivery_attempt_already_sending_is_not_sent_again() -> None:
    session = FakeSession()
    attempt = EmailDeliveryAttempt(
        id=uuid4(),
        ticket_id=uuid4(),
        email_message_id=uuid4(),
        idempotency_key="in-flight",
        recipient_address="customer@example.com",
        status="sending",
        attempt_count=1,
    )
    session.add(attempt)

    result = await mark_delivery_started(session, attempt.id)

    assert result is not None
    assert result.status == "sending"
    assert attempt.attempt_count == 1


@pytest.mark.asyncio
async def test_retry_after_sent_attempt_does_not_call_gmail_twice() -> None:
    session = FakeSession()
    ticket_id = uuid4()
    created = await create_delivery_attempt(
        session,
        ticket_id=ticket_id,
        gmail_thread_id="thread-duplicate-proof",
        sender_address="support@example.com",
        recipient_address="customer@example.com",
        subject="Re: Help",
        body_text="One safe reply.",
        idempotency_key="duplicate-proof",
    )
    attempt_id = UUID(created.attempt_id)

    class FakeSendRequest:
        def execute(self) -> dict[str, str]:
            calls["count"] += 1
            return {"id": "gmail-provider-1"}

    class FakeMessages:
        def send(self, **_kwargs: object) -> FakeSendRequest:
            return FakeSendRequest()

    class FakeUsers:
        def messages(self) -> FakeMessages:
            return FakeMessages()

    class FakeGmail:
        def users(self) -> FakeUsers:
            return FakeUsers()

    calls = {"count": 0}
    first = await deliver_with_gmail(
        session,
        FakeGmail(),
        attempt_id,
        sender_address="support@example.com",
        recipient_address="customer@example.com",
        subject="Re: Help",
        body_text="One safe reply.",
        gmail_thread_id="thread-duplicate-proof",
    )
    second = await deliver_with_gmail(
        session,
        FakeGmail(),
        attempt_id,
        sender_address="support@example.com",
        recipient_address="customer@example.com",
        subject="Re: Help",
        body_text="One safe reply.",
        gmail_thread_id="thread-duplicate-proof",
    )

    assert first is not None and first.status == "sent"
    assert second is not None and second.status == "sent"
    assert calls["count"] == 1


@pytest.mark.asyncio
async def test_duplicate_delivery_key_does_not_create_new_attempt() -> None:
    session = FakeSession()
    existing = EmailDeliveryAttempt(
        id=uuid4(),
        ticket_id=uuid4(),
        email_message_id=uuid4(),
        idempotency_key="same-key",
        recipient_address="customer@example.com",
        status="pending",
    )
    session.existing_attempt = existing

    result = await create_delivery_attempt(
        session,
        ticket_id=uuid4(),
        gmail_thread_id="thread-1",
        sender_address="support@example.com",
        recipient_address="customer@example.com",
        subject="Re: Help",
        body_text="Duplicate-safe reply.",
        idempotency_key="same-key",
    )

    assert result.status == "duplicate"
    assert result.attempt_id == str(existing.id)


class _ModeChangedSession:
    def __init__(self, attempt: EmailDeliveryAttempt) -> None:
        self.attempt = attempt
        self.added: list[object] = []

    async def scalar(self, _statement: object) -> str:
        return "dry_run"

    async def get(
        self,
        model: type[object],
        object_id: UUID,
        **_kwargs: object,
    ) -> object | None:
        if model is EmailDeliveryAttempt and object_id == self.attempt.id:
            return self.attempt
        return None

    def add(self, value: object) -> None:
        self.added.append(value)

    async def commit(self) -> None:
        return None


@pytest.mark.asyncio
async def test_automatic_delivery_rechecks_mode_before_provider_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempt = EmailDeliveryAttempt(
        id=uuid4(),
        ticket_id=uuid4(),
        email_message_id=uuid4(),
        idempotency_key="mode-race",
        recipient_address="customer@example.com",
        status="pending",
    )
    session = _ModeChangedSession(attempt)
    prepared = PreparedReply(
        ticket_id=attempt.ticket_id,
        draft_id=None,
        attempt_id=attempt.id,
        expected_ticket_version=1,
        sender_address="support@example.com",
        recipient_address="customer@example.com",
        subject="Re: Help",
        body_text="Safe reply",
        gmail_thread_id="thread-1",
        in_reply_to="inbound-1",
        automatic=True,
        automation_mode="live",
    )

    def provider_must_not_be_called(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("provider call was not fenced after mode change")

    monkeypatch.setattr(
        "backend.app.email_delivery.workflow.build_gmail_service",
        provider_must_not_be_called,
    )

    result = await execute_prepared_reply(
        session,
        Settings(automation_mode="live"),
        prepared,
    )

    assert result.status == "suppressed"
    assert attempt.status == "failed"
    assert attempt.last_error_code == "AUTOMATION_MODE_CHANGED"
