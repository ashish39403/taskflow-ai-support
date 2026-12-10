"""Provider-neutral Gmail message models."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class GmailMessage:
    message_id: str
    thread_id: str
    sender_address: str
    subject: str | None
    body: str
    received_at: datetime | None = None
    label_ids: tuple[str, ...] = ()
    has_attachments: bool = False


@dataclass(frozen=True)
class NormalizedMessage:
    message_id: str
    thread_id: str
    sender_address: str
    subject: str | None
    body_text: str
    received_at: datetime | None
    has_attachments: bool
    is_outgoing: bool
    is_spam: bool = False

