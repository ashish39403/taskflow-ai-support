"""Graceful PostgreSQL worker loop with a provider-call-free transaction seam."""

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .errors import PermanentJobError, RetryableJobError
from .repository import (
    JobLease,
    claim_next_job,
    complete_job,
    fail_job,
    heartbeat_job,
    recover_stale_jobs,
)

JobHandler = Callable[[JobLease], Awaitable[None]]


@dataclass
class WorkerMetrics:
    claimed: int = 0
    completed: int = 0
    retried: int = 0
    dead_lettered: int = 0
    superseded: int = 0
    recovered: int = 0
    heartbeats: int = 0
    heartbeat_failures: int = 0
    lease_lost: int = 0


class Worker:
    """Deep worker interface hiding claim, lease, retry, and shutdown policy."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        handler: JobHandler,
        *,
        worker_id: str,
        lease_seconds: int = 60,
        poll_interval_seconds: float = 1.0,
        heartbeat_interval_seconds: float | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._handler = handler
        self._worker_id = worker_id
        self._lease_seconds = lease_seconds
        self._poll_interval_seconds = poll_interval_seconds
        self._heartbeat_interval_seconds = heartbeat_interval_seconds or max(
            1.0, lease_seconds / 3
        )
        self._stop_event = asyncio.Event()
        self.metrics = WorkerMetrics()

    async def startup(self) -> int:
        """Recover stale leases before accepting new work."""

        async with self._session_factory() as session:
            recovered = await recover_stale_jobs(session)
        self.metrics.recovered += recovered
        return recovered

    async def run_once(self) -> str:
        """Claim and execute at most one job; external calls run outside transactions."""

        async with self._session_factory() as session:
            lease = await claim_next_job(
                session,
                worker_id=self._worker_id,
                lease_seconds=self._lease_seconds,
            )
        if lease is None:
            return "idle"
        if lease.status == "superseded":
            self.metrics.superseded += 1
            return "superseded"

        self.metrics.claimed += 1
        try:
            await self._run_handler_with_heartbeat(lease)
        except RetryableJobError as exc:
            outcome = await self._record_failure(
                lease,
                error_code=exc.code,
                error_summary=str(exc) or "Retryable job failure.",
                retryable=True,
            )
        except PermanentJobError as exc:
            outcome = await self._record_failure(
                lease,
                error_code=exc.code,
                error_summary=str(exc) or "Permanent job failure.",
                retryable=False,
            )
        except Exception:  # noqa: BLE001
            outcome = await self._record_failure(
                lease,
                error_code="UNEXPECTED_FAILURE",
                error_summary="Unexpected worker failure.",
                retryable=True,
            )
        else:
            async with self._session_factory() as session:
                completed = await complete_job(session, lease)
            if completed:
                self.metrics.completed += 1
            else:
                self.metrics.lease_lost += 1
            return "completed" if completed else "lease_lost"

        if outcome == "retryable":
            self.metrics.retried += 1
        elif outcome == "dead_letter":
            self.metrics.dead_lettered += 1
        return outcome or "lease_lost"

    async def _run_handler_with_heartbeat(self, lease: JobLease) -> None:
        heartbeat_task = asyncio.create_task(self._heartbeat_loop(lease))
        try:
            await self._handler(lease)
        finally:
            heartbeat_task.cancel()
            with suppress(asyncio.CancelledError):
                await heartbeat_task

    async def _heartbeat_loop(self, lease: JobLease) -> None:
        while True:
            await asyncio.sleep(self._heartbeat_interval_seconds)
            try:
                async with self._session_factory() as session:
                    renewed = await heartbeat_job(
                        session, lease, lease_seconds=self._lease_seconds
                    )
            except Exception:  # noqa: BLE001
                self.metrics.heartbeat_failures += 1
                continue
            if not renewed:
                self.metrics.heartbeat_failures += 1
                return
            self.metrics.heartbeats += 1

    async def _record_failure(
        self,
        lease: JobLease,
        *,
        error_code: str,
        error_summary: str,
        retryable: bool,
    ) -> str | None:
        async with self._session_factory() as session:
            return await fail_job(
                session,
                lease,
                error_code=error_code,
                error_summary=error_summary,
                retryable=retryable,
            )

    async def run_forever(self) -> None:
        await self.startup()
        while not self._stop_event.is_set():
            outcome = await self.run_once()
            if outcome == "idle":
                try:
                    await asyncio.wait_for(
                        self._stop_event.wait(), timeout=self._poll_interval_seconds
                    )
                except TimeoutError:
                    pass

    def request_shutdown(self) -> None:
        self._stop_event.set()

    def health(self) -> dict[str, int | str]:
        return {"status": "ready", **vars(self.metrics)}
