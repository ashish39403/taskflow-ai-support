"""Gmail outbound sender with conservative ambiguity handling."""

from __future__ import annotations

import base64
from email.message import EmailMessage
from typing import Any


class GmailSendError(RuntimeError):
    """Provider send failed; ``ambiguous`` means acceptance is unknown."""

    def __init__(self, message: str, *, ambiguous: bool) -> None:
        super().__init__(message)
        self.ambiguous = ambiguous


def send_message(
    service: Any,
    *,
    sender_address: str,
    recipient_address: str,
    subject: str,
    body_text: str,
    thread_id: str,
    in_reply_to: str | None = None,
) -> str:
    """Send one Gmail message and return the provider message ID.

    The Gmail API call is synchronous, so callers should run this function in
    a worker thread and keep database transactions closed while it executes.
    """

    message = EmailMessage()
    message["From"] = sender_address
    message["To"] = recipient_address
    message["Subject"] = subject
    if in_reply_to:
        message["In-Reply-To"] = in_reply_to
        message["References"] = in_reply_to
    message.set_content(body_text)
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    try:
        response = (
            service.users()
            .messages()
            .send(userId="me", body={"raw": raw, "threadId": thread_id})
            .execute()
        )
    except Exception as exc:
        provider_status = getattr(getattr(exc, "resp", None), "status", None)
        ambiguous = not isinstance(provider_status, int) or provider_status >= 500
        raise GmailSendError(
            "Gmail did not confirm the outbound message",
            ambiguous=ambiguous,
        ) from exc
    provider_message_id = response.get("id") if isinstance(response, dict) else None
    if not provider_message_id:
        raise GmailSendError(
            "Gmail returned no message ID",
            ambiguous=True,
        )
    return str(provider_message_id)
