"""Runtime construction seam for the PostgreSQL worker process.

The concrete job handlers are intentionally supplied by the application layer.
This keeps M5 responsible for durable execution while M6 owns AI workflow
behavior and provider calls.
"""

from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.app.automation.workflow import build_workflow_handler
from backend.app.config import Settings

from .errors import PermanentJobError
from .repository import JobLease
from .worker import JobHandler, Worker


def build_worker(
    session_factory: async_sessionmaker[AsyncSession],
    handler: JobHandler,
    *,
    worker_id: str,
    lease_seconds: int = 60,
    poll_interval_seconds: float = 1.0,
    heartbeat_interval_seconds: float | None = None,
) -> Worker:
    """Build a worker with explicit application-owned job dispatch."""

    return Worker(
        session_factory,
        handler,
        worker_id=worker_id,
        lease_seconds=lease_seconds,
        poll_interval_seconds=poll_interval_seconds,
        heartbeat_interval_seconds=heartbeat_interval_seconds,
    )


def unsupported_job_handler() -> Callable[[JobLease], Awaitable[None]]:
    """Placeholder boundary that must not silently complete unknown jobs.

    M6 replaces this with the real job dispatcher. Keeping it explicit prevents
    a worker process from acknowledging work without executing business logic.
    """

    async def handle(_lease: JobLease) -> None:
        raise PermanentJobError("No application job handler has been registered")

    return handle


def build_application_worker(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    *,
    worker_id: str,
    lease_seconds: int = 60,
    poll_interval_seconds: float = 1.0,
    heartbeat_interval_seconds: float | None = None,
) -> Worker:
    """Build the mode-aware workflow worker with explicit provider boundaries."""

    return build_worker(
        session_factory,
        build_workflow_handler(session_factory, settings),
        worker_id=worker_id,
        lease_seconds=lease_seconds,
        poll_interval_seconds=poll_interval_seconds,
        heartbeat_interval_seconds=heartbeat_interval_seconds,
    )
