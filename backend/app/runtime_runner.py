"""Run the durable Taskflow worker and Gmail poller together."""

from __future__ import annotations

import asyncio
import logging
import os

from backend.app.config import get_settings
from backend.app.db.session import build_session_factory
from backend.app.email_delivery.service import recover_stale_sending_attempts
from backend.app.gmail.poller import run as run_gmail_poller

from .jobs.runtime import build_application_worker

logger = logging.getLogger("taskflow.runtime")


async def run() -> None:
    """Start the worker and Gmail intake loops until the process is stopped."""

    settings = get_settings()
    session_factory = build_session_factory(settings)
    async with session_factory() as session:
        recovered = await recover_stale_sending_attempts(session)
    if recovered:
        logger.warning("recovered_stale_delivery_attempts count=%s", recovered)

    worker = build_application_worker(
        session_factory,
        settings,
        worker_id=os.getenv("TASKFLOW_WORKER_ID", "taskflow-worker-local"),
    )
    async with asyncio.TaskGroup() as tasks:
        tasks.create_task(worker.run_forever(), name="taskflow-worker")
        tasks.create_task(run_gmail_poller(), name="taskflow-gmail-poller")


def main() -> None:
    logging.basicConfig(
        level=get_settings().log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    asyncio.run(run())


if __name__ == "__main__":
    main()
