"""Durable Gmail intake poller for the configured support mailbox."""

from __future__ import annotations

import argparse
import asyncio
import logging

from backend.app.config import get_settings
from backend.app.db.session import build_session_factory

from .client import build_gmail_service
from .service import sync_mailbox
from .state import mark_sync_success

logger = logging.getLogger("taskflow.gmail.poller")


async def poll_once() -> None:
    settings = get_settings()
    service = build_gmail_service(settings)
    async with build_session_factory(settings)() as session:
        result = await sync_mailbox(
            service,
            session,
            support_address=settings.gmail_support_email or "",
            max_messages=settings.gmail_sync_max_messages,
        )
    logger.info(
        "gmail_poll_complete messages_seen=%s messages_ingested=%s duplicates=%s ignored_outgoing=%s full_sync=%s",
        result.messages_seen,
        result.messages_ingested,
        result.duplicates,
        result.ignored_outgoing,
        result.used_full_sync,
    )


async def bootstrap_cursor() -> None:
    """Set the current Gmail cursor without importing historical mail."""

    settings = get_settings()
    service = build_gmail_service(settings)
    profile = service.users().getProfile(userId="me").execute()
    history_id = profile.get("historyId")
    if not history_id:
        raise RuntimeError("Gmail profile did not return a history cursor")
    async with build_session_factory(settings)() as session:
        await mark_sync_success(
            session,
            mailbox_key="support",
            history_id=str(history_id),
        )
    logger.info("gmail_cursor_bootstrapped")


async def run(*, once: bool = False) -> None:
    settings = get_settings()
    interval = settings.gmail_poll_interval_seconds
    while True:
        try:
            await poll_once()
        except Exception:
            logger.exception("gmail_poll_failed")
        if once:
            return
        await asyncio.sleep(interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="Taskflow Gmail intake poller")
    parser.add_argument("--once", action="store_true", help="poll one time and exit")
    parser.add_argument(
        "--bootstrap",
        action="store_true",
        help="set the current Gmail cursor without importing old messages",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.bootstrap:
        asyncio.run(bootstrap_cursor())
    else:
        asyncio.run(run(once=args.once))


if __name__ == "__main__":
    main()
