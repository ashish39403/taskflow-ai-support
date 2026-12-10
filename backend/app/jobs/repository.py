"""Small, transactional job-state interface for the worker module."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from random import Random
from typing import Literal
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import BackgroundJob, Ticket

JobStatus = Literal["running", "superseded"]


@dataclass(frozen=True)
class JobLease:
    id: UUID
    job_type: str
    ticket_id: UUID | None
    ticket_version: int | None
    attempt_count: int
    max_attempts: int
    worker_id: str
    status: JobStatus


def retry_delay_seconds(
    attempt_count: int,
    *,
    base_seconds: float = 5.0,
    max_seconds: float = 3600.0,
    jitter_ratio: float = 0.2,
    random_value: float = 0.5,
) -> float:
    """Return exponential backoff with bounded deterministic jitter."""

    if attempt_count < 1:
        raise ValueError("attempt_count must be at least one")
    if not 0 <= random_value <= 1:
        raise ValueError("random_value must be between zero and one")
    delay = min(max_seconds, base_seconds * (2 ** (attempt_count - 1)))
    jitter = (random_value * 2 - 1) * jitter_ratio
    return max(0.0, min(max_seconds, delay * (1 + jitter)))


async def recover_stale_jobs(
    session: AsyncSession, *, now: datetime | None = None
) -> int:
    """Return expired leases to the retryable queue in one transaction."""

    current = now or datetime.now(UTC)
    async with session.begin():
        result = await session.execute(
            update(BackgroundJob)
            .where(
                BackgroundJob.status == "running",
                BackgroundJob.lease_expires_at.is_not(None),
                BackgroundJob.lease_expires_at <= current,
            )
            .values(
                status="retryable",
                available_at=current,
                lease_owner=None,
                lease_expires_at=None,
                last_heartbeat_at=None,
                last_error_code="LEASE_EXPIRED",
                last_error_summary="Worker lease expired; job returned to queue.",
            )
        )
    return result.rowcount or 0


async def claim_next_job(
    session: AsyncSession,
    *,
    worker_id: str,
    lease_seconds: int = 60,
    now: datetime | None = None,
) -> JobLease | None:
    """Atomically claim one eligible job using row locking and skip-locked."""

    current = now or datetime.now(UTC)
    lease_expires = current + timedelta(seconds=lease_seconds)
    async with session.begin():
        statement = (
            select(BackgroundJob)
            .where(
                BackgroundJob.status.in_(["queued", "retryable"]),
                BackgroundJob.available_at <= current,
            )
            .order_by(
                BackgroundJob.priority.desc(),
                BackgroundJob.available_at.asc(),
                BackgroundJob.created_at.asc(),
            )
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        job = await session.scalar(statement)
        if job is None:
            return None

        if job.ticket_id is not None and job.ticket_version is not None:
            current_version = await session.scalar(
                select(Ticket.version).where(Ticket.id == job.ticket_id)
            )
            if current_version != job.ticket_version:
                job.status = "superseded"
                job.completed_at = current
                job.last_error_code = "SUPERSEDED"
                job.last_error_summary = "A newer ticket version made this job stale."
                return JobLease(
                    id=job.id,
                    job_type=job.job_type,
                    ticket_id=job.ticket_id,
                    ticket_version=job.ticket_version,
                    attempt_count=job.attempt_count,
                    max_attempts=job.max_attempts,
                    worker_id=worker_id,
                    status="superseded",
                )

        job.status = "running"
        job.attempt_count += 1
        job.lease_owner = worker_id
        job.lease_expires_at = lease_expires
        job.started_at = job.started_at or current
        job.last_heartbeat_at = current
        return JobLease(
            id=job.id,
            job_type=job.job_type,
            ticket_id=job.ticket_id,
            ticket_version=job.ticket_version,
            attempt_count=job.attempt_count,
            max_attempts=job.max_attempts,
            worker_id=worker_id,
            status="running",
        )


async def heartbeat_job(
    session: AsyncSession,
    lease: JobLease,
    *,
    lease_seconds: int = 60,
    now: datetime | None = None,
) -> bool:
    current = now or datetime.now(UTC)
    async with session.begin():
        result = await session.execute(
            update(BackgroundJob)
            .where(
                BackgroundJob.id == lease.id,
                BackgroundJob.status == "running",
                BackgroundJob.lease_owner == lease.worker_id,
            )
            .values(
                lease_expires_at=current + timedelta(seconds=lease_seconds),
                last_heartbeat_at=current,
            )
        )
    return bool(result.rowcount)


async def complete_job(
    session: AsyncSession, lease: JobLease, *, now: datetime | None = None
) -> bool:
    current = now or datetime.now(UTC)
    async with session.begin():
        result = await session.execute(
            update(BackgroundJob)
            .where(
                BackgroundJob.id == lease.id,
                BackgroundJob.status == "running",
                BackgroundJob.lease_owner == lease.worker_id,
            )
            .values(
                status="completed",
                completed_at=current,
                lease_owner=None,
                lease_expires_at=None,
                last_heartbeat_at=current,
            )
        )
    return bool(result.rowcount)


async def fail_job(
    session: AsyncSession,
    lease: JobLease,
    *,
    error_code: str,
    error_summary: str,
    retryable: bool,
    now: datetime | None = None,
    random_value: float | None = None,
) -> Literal["retryable", "dead_letter"] | None:
    """Classify a failed lease and commit the next durable state."""

    current = now or datetime.now(UTC)
    if retryable and lease.attempt_count < lease.max_attempts:
        decision: Literal["retryable", "dead_letter"] = "retryable"
        delay = retry_delay_seconds(
            lease.attempt_count,
            random_value=random_value
            if random_value is not None
            else Random().random(),
        )
        values = {
            "status": decision,
            "available_at": current + timedelta(seconds=delay),
            "lease_owner": None,
            "lease_expires_at": None,
            "last_heartbeat_at": None,
            "last_error_code": error_code[:64],
            "last_error_summary": error_summary[:500],
        }
    else:
        decision = "dead_letter"
        values = {
            "status": decision,
            "completed_at": current,
            "lease_owner": None,
            "lease_expires_at": None,
            "last_heartbeat_at": current,
            "last_error_code": error_code[:64],
            "last_error_summary": error_summary[:500],
        }

    async with session.begin():
        result = await session.execute(
            update(BackgroundJob)
            .where(
                BackgroundJob.id == lease.id,
                BackgroundJob.status == "running",
                BackgroundJob.lease_owner == lease.worker_id,
            )
            .values(**values)
        )
    return decision if result.rowcount else None
