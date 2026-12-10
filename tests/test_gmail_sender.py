import base64
from email import policy
from email.parser import BytesParser

import pytest

from backend.app.gmail.sender import GmailSendError, send_message


class FakeRequest:
    def __init__(self, response):
        self.response = response

    def execute(self):
        return self.response


class FakeMessages:
    def __init__(self):
        self.body = None

    def send(self, *, userId, body):
        assert userId == "me"
        self.body = body
        return FakeRequest({"id": "gmail-message-1"})


class FakeUsers:
    def __init__(self, messages):
        self._messages = messages

    def messages(self):
        return self._messages


class FakeService:
    def __init__(self):
        self.sent = FakeMessages()

    def users(self):
        return FakeUsers(self.sent)


def test_send_message_preserves_thread_and_headers() -> None:
    service = FakeService()

    provider_id = send_message(
        service,
        sender_address="support@example.com",
        recipient_address="customer@example.com",
        subject="Re: Help",
        body_text="Here are the documented steps.",
        thread_id="thread-1",
        in_reply_to="gmail-inbound-1",
    )

    assert provider_id == "gmail-message-1"
    assert service.sent.body["threadId"] == "thread-1"
    message = BytesParser(policy=policy.default).parsebytes(
        base64.urlsafe_b64decode(service.sent.body["raw"])
    )
    assert message["To"] == "customer@example.com"
    assert message["In-Reply-To"] == "gmail-inbound-1"
    assert message.get_body(preferencelist=("plain",)).get_content().strip() == (
        "Here are the documented steps."
    )


def test_provider_failure_is_marked_ambiguous_for_unknown_status() -> None:
    class FailingRequest:
        def execute(self):
            raise TimeoutError("network timeout")

    class FailingMessages(FakeMessages):
        def send(self, *, userId, body):
            return FailingRequest()

    class FailingService(FakeService):
        def __init__(self):
            self.sent = FailingMessages()

    with pytest.raises(GmailSendError, match="did not confirm") as exc_info:
        send_message(
            FailingService(),
            sender_address="support@example.com",
            recipient_address="customer@example.com",
            subject="Re: Help",
            body_text="Reply",
            thread_id="thread-1",
        )
    assert exc_info.value.ambiguous is True
