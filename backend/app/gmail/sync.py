"""Read-only Gmail history synchronization boundary."""

import base64
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parseaddr
from typing import Any

from .models import GmailMessage


class GmailCursorInvalid(RuntimeError):
    """Raised when Gmail no longer accepts the stored history cursor."""


@dataclass(frozen=True)
class GmailSyncPage:
    messages: tuple[GmailMessage, ...]
    next_history_id: str


def _decode_body(data: str | None) -> str:
    if not data:
        return ""
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding).decode("utf-8", errors="replace")


def _walk_parts(payload: dict[str, Any]) -> list[dict[str, Any]]:
    parts = payload.get("parts") or []
    if not parts:
        return [payload]
    result: list[dict[str, Any]] = []
    for part in parts:
        result.extend(_walk_parts(part))
    return result


def _header_map(payload: dict[str, Any]) -> dict[str, str]:
    return {
        item.get("name", "").casefold(): item.get("value", "")
        for item in payload.get("headers", [])
        if item.get("name")
    }


def parse_gmail_message(raw: dict[str, Any]) -> GmailMessage:
    """Convert a Gmail `format=full` response to a provider-neutral model."""

    payload = raw.get("payload") or {}
    headers = _header_map(payload)
    parts = _walk_parts(payload)
    plain_parts = [part for part in parts if part.get("mimeType") == "text/plain"]
    html_parts = [part for part in parts if part.get("mimeType") == "text/html"]
    selected_parts = plain_parts or html_parts
    body = "\n".join(
        _decode_body((part.get("body") or {}).get("data"))
        for part in selected_parts
    )
    has_attachments = any(
        part.get("filename") or part.get("mimeType") not in {"text/plain", "text/html"}
        for part in parts
    )
    internal_date = raw.get("internalDate")
    received_at = (
        datetime.fromtimestamp(int(internal_date) / 1000, tz=UTC)
        if internal_date
        else None
    )
    return GmailMessage(
        message_id=raw["id"],
        thread_id=raw["threadId"],
        sender_address=parseaddr(headers.get("from", ""))[1].casefold(),
        subject=headers.get("subject") or None,
        body=body,
        received_at=received_at,
        label_ids=tuple(raw.get("labelIds") or ()),
        has_attachments=has_attachments,
    )


def fetch_message(service: Any, message_id: str) -> GmailMessage:
    """Fetch one message body from Gmail without sending or mutating mail."""

    raw = service.users().messages().get(userId="me", id=message_id, format="full").execute()
    return parse_gmail_message(raw)


def sync_full_mailbox(
    service: Any, *, max_messages: int | None = None
) -> GmailSyncPage:
    """Read the mailbox history through the current profile cursor.

    This is the recovery path for an expired Gmail history cursor and the
    initial import path. It is intentionally read-only and deduplicates IDs
    before fetching message bodies.
    """

    message_ids: list[str] = []
    page_token: str | None = None
    while True:
        response = service.users().messages().list(
            userId="me",
            includeSpamTrash=False,
            pageToken=page_token,
        ).execute()
        for item in response.get("messages", []):
            message_id = item.get("id")
            if message_id and message_id not in message_ids:
                message_ids.append(message_id)
                if max_messages is not None and len(message_ids) >= max_messages:
                    break
        if max_messages is not None and len(message_ids) >= max_messages:
            break
        page_token = response.get("nextPageToken")
        if not page_token:
            break

    profile = service.users().getProfile(userId="me").execute()
    next_history_id = profile.get("historyId")
    if not next_history_id:
        raise RuntimeError("Gmail profile did not return a history cursor")
    return GmailSyncPage(
        messages=tuple(fetch_message(service, message_id) for message_id in message_ids),
        next_history_id=next_history_id,
    )


def sync_history(service: Any, start_history_id: str) -> GmailSyncPage:
    """Read `messageAdded` events after a stored history cursor."""

    message_ids: list[str] = []
    page_token: str | None = None
    latest_history_id = start_history_id
    try:
        while True:
            request = service.users().history().list(
                userId="me",
                startHistoryId=start_history_id,
                historyTypes=["messageAdded"],
                pageToken=page_token,
            )
            response = request.execute()
            latest_history_id = response.get("historyId", latest_history_id)
            for history_item in response.get("history", []):
                for added in history_item.get("messagesAdded", []):
                    message_id = (added.get("message") or {}).get("id")
                    if message_id and message_id not in message_ids:
                        message_ids.append(message_id)
            page_token = response.get("nextPageToken")
            if not page_token:
                break
    except Exception as exc:
        status = getattr(getattr(exc, "resp", None), "status", None)
        if status == 404:
            raise GmailCursorInvalid("Gmail history cursor is invalid") from exc
        raise

    return GmailSyncPage(
        messages=tuple(fetch_message(service, message_id) for message_id in message_ids),
        next_history_id=latest_history_id,
    )
