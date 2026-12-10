from backend.app.gmail.models import GmailMessage
from backend.app.gmail.normalization import (
    normalize_body,
    normalize_headers,
    normalize_message,
)


def test_html_and_quoted_content_are_normalized() -> None:
    body = "<p>Hello&nbsp;there</p><p>New step.</p><br>-- <br>signature"

    assert normalize_body(body) == "Hello\xa0there\nNew step."


def test_outgoing_message_is_marked_without_entering_inbound_flow() -> None:
    message = GmailMessage(
        message_id="m-1",
        thread_id="t-1",
        sender_address="support@example.com",
        subject="Re: Help",
        body="Done",
        label_ids=("SENT",),
    )

    normalized = normalize_message(message, "support@example.com")

    assert normalized.is_outgoing is True
    assert normalized.sender_address == "support@example.com"


def test_headers_are_case_insensitive() -> None:
    headers = normalize_headers(
        [{"name": "Subject", "value": "Help"}, {"name": "FROM", "value": "a@b.com"}]
    )

    assert headers == {"subject": "Help", "from": "a@b.com"}


def test_spam_label_is_preserved_as_a_safe_ingestion_boundary() -> None:
    message = GmailMessage(
        message_id="spam-1",
        thread_id="spam-thread",
        sender_address="sender@example.com",
        subject="Spam",
        body="Untrusted content",
        label_ids=("SPAM",),
    )

    normalized = normalize_message(message, "support@example.com")

    assert normalized.is_spam is True
