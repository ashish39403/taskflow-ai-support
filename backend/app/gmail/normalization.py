"""Deterministic Gmail body normalization and loop-safety rules."""

import re
from collections.abc import Iterable

from bs4 import BeautifulSoup

from .models import GmailMessage, NormalizedMessage

_REPLY_SEPARATOR = re.compile(
    r"(?:^|\n)(?:On .+ wrote:\s*$|-----Original Message-----\s*$)",
    re.IGNORECASE,
)
_WHITESPACE = re.compile(r"[ \t]+")


def html_to_text(value: str) -> str:
    """Convert HTML email to readable text without executing or preserving markup."""

    soup = BeautifulSoup(value, "html.parser")
    for element in soup(["script", "style", "noscript"]):
        element.decompose()
    for break_tag in soup.find_all("br"):
        break_tag.replace_with("\n")
    return soup.get_text("\n")


def remove_quoted_reply(value: str) -> str:
    """Keep the newest message and remove common quoted-history sections."""

    lines = value.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    kept: list[str] = []
    for line in lines:
        if line.lstrip().startswith(">"):
            continue
        if _REPLY_SEPARATOR.search("\n".join(kept + [line])):
            break
        kept.append(line)
    return "\n".join(kept)


def remove_signature(value: str) -> str:
    """Remove the conventional plain-text signature delimiter and content."""

    return re.split(r"\n-- ?\n", value, maxsplit=1)[0]


def normalize_body(value: str) -> str:
    """Normalize a body while preserving meaningful line and paragraph boundaries."""

    text = html_to_text(value) if "<" in value and ">" in value else value
    text = remove_quoted_reply(text)
    text = remove_signature(text)
    lines = [_WHITESPACE.sub(" ", line).strip() for line in text.splitlines()]
    paragraphs: list[str] = []
    for line in lines:
        if line:
            paragraphs.append(line)
        elif paragraphs and paragraphs[-1] != "":
            paragraphs.append("")
    return "\n".join(paragraphs).strip()


def is_outgoing(message: GmailMessage, support_address: str) -> bool:
    """Identify messages that must not re-enter the inbound workflow."""

    return (
        "SENT" in {label.upper() for label in message.label_ids}
        or message.sender_address.casefold() == support_address.casefold()
    )


def normalize_message(message: GmailMessage, support_address: str) -> NormalizedMessage:
    """Create the persistence-safe representation for a Gmail message."""

    return NormalizedMessage(
        message_id=message.message_id,
        thread_id=message.thread_id,
        sender_address=message.sender_address.strip().casefold(),
        subject=message.subject.strip() if message.subject else None,
        body_text=normalize_body(message.body),
        received_at=message.received_at,
        has_attachments=message.has_attachments,
        is_outgoing=is_outgoing(message, support_address),
        is_spam="SPAM" in message.label_ids,
    )


def normalize_headers(headers: Iterable[dict[str, str]]) -> dict[str, str]:
    """Normalize Gmail header names for deterministic extraction."""

    return {
        item.get("name", "").casefold(): item.get("value", "")
        for item in headers
        if item.get("name")
    }
