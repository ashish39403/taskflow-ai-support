"""Command-line entrypoint for the durable M6 background worker."""

import asyncio
import os

from backend.app.config import get_settings
from backend.app.db.session import build_session_factory
from backend.app.email_delivery.service import recover_stale_sending_attempts

from .runtime import build_application_worker


async def run() -> None:
    settings = get_settings()
    session_factory = build_session_factory(settings)
    async with session_factory() as session:
        await recover_stale_sending_attempts(session)
    worker_id = os.getenv("TASKFLOW_WORKER_ID", "taskflow-worker-local")
    worker = build_application_worker(
        session_factory,
        settings,
        worker_id=worker_id,
    )
    await worker.run_forever()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
