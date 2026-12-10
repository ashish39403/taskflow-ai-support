import asyncio
from typing import Self
from uuid import uuid4

import pytest
from sqlalchemy.dialects import postgresql

from backend.app.jobs.errors import RetryableJobError
from backend.app.jobs.repository import (
    JobLease,
    claim_next_job,
    complete_job,
    fail_job,
    heartbeat_job,
    recover_stale_jobs,
    retry_delay_seconds,
)
from backend.app.jobs.worker import Worker


def test_retry_delay_is_bounded_and_deterministic() -> None:
    assert retry_delay_seconds(1, random_value=0.5) == 5
    assert retry_delay_seconds(3, random_value=1.0) == 24
    assert retry_delay_seconds(20, max_seconds=60, random_value=1.0) == 60


class _Transaction:
    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None


class _StatementSession:
    def __init__(self) -> None:
        self.statement = None

    def begin(self) -> _Transaction:
        return _Transaction()

    async def scalar(self, statement: object) -> None:
        self.statement = statement


class _Result:
    def __init__(self, rowcount: int) -> None:
        self.rowcount = rowcount


class _ExecuteSession:
    def __init__(self, rowcount: int = 1) -> None:
        self.statement = None
        self.rowcount = rowcount

    def begin(self) -> _Transaction:
        return _Transaction()

    async def execute(self, statement: object) -> _Result:
        self.statement = statement
        return _Result(self.rowcount)


@pytest.mark.asyncio
async def test_claim_interface_uses_skip_locked() -> None:
    session = _StatementSession()

    lease = await claim_next_job(session, worker_id="worker-a")

    assert lease is None
    sql = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in sql
    assert "SKIP LOCKED" in sql


def _lease(*, attempt_count: int = 1, max_attempts: int = 5) -> JobLease:
    return JobLease(
        id=uuid4(),
        job_type="process_inbound_email",
        ticket_id=uuid4(),
        ticket_version=1,
        attempt_count=attempt_count,
        max_attempts=max_attempts,
        worker_id="worker-a",
        status="running",
    )


@pytest.mark.asyncio
async def test_stale_recovery_requeues_only_expired_running_jobs() -> None:
    session = _ExecuteSession()

    recovered = await recover_stale_jobs(session)

    assert recovered == 1
    compiled = session.statement.compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert compiled.params["status_1"] == "running"
    assert "lease_expires_at" in sql
    assert "status" in compiled.params
    assert compiled.params["status"] == "retryable"


@pytest.mark.asyncio
async def test_heartbeat_and_completion_require_lease_owner() -> None:
    lease = _lease()
    heartbeat_session = _ExecuteSession()
    complete_session = _ExecuteSession()

    assert await heartbeat_job(heartbeat_session, lease) is True
    assert await complete_job(complete_session, lease) is True

    heartbeat_sql = str(
        heartbeat_session.statement.compile(dialect=postgresql.dialect())
    )
    complete_compiled = complete_session.statement.compile(
        dialect=postgresql.dialect()
    )
    complete_sql = str(complete_compiled)
    assert "lease_owner" in heartbeat_sql
    assert "lease_owner" in complete_sql
    assert complete_compiled.params["status"] == "completed"


@pytest.mark.asyncio
async def test_retry_exhaustion_moves_job_to_dead_letter() -> None:
    session = _ExecuteSession()

    outcome = await fail_job(
        session,
        _lease(attempt_count=5, max_attempts=5),
        error_code="PROVIDER_TIMEOUT",
        error_summary="provider timed out",
        retryable=True,
        random_value=0.5,
    )

    assert outcome == "dead_letter"
    compiled = session.statement.compile(dialect=postgresql.dialect())
    assert compiled.params["status"] == "dead_letter"


@pytest.mark.asyncio
async def test_non_retryable_failure_dead_letters_immediately() -> None:
    session = _ExecuteSession()

    outcome = await fail_job(
        session,
        _lease(attempt_count=1, max_attempts=5),
        error_code="INVALID_INPUT",
        error_summary="malformed fixture",
        retryable=False,
    )

    assert outcome == "dead_letter"


class _SessionContext:
    async def __aenter__(self) -> object:
        return object()

    async def __aexit__(self, *_: object) -> None:
        return None


class _SessionFactory:
    def __call__(self) -> _SessionContext:
        return _SessionContext()


@pytest.mark.asyncio
async def test_worker_retries_without_holding_a_database_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lease = JobLease(
        id=uuid4(),
        job_type="process_inbound_email",
        ticket_id=uuid4(),
        ticket_version=1,
        attempt_count=1,
        max_attempts=5,
        worker_id="worker-a",
        status="running",
    )
    calls: list[str] = []

    async def fake_claim(*_: object, **__: object) -> JobLease:
        calls.append("claim")
        return lease

    async def fake_fail(*_: object, **__: object) -> str:
        calls.append("fail")
        return "retryable"

    async def handler(_lease: JobLease) -> None:
        calls.append("handler")
        raise RetryableJobError("provider timeout")

    monkeypatch.setattr("backend.app.jobs.worker.claim_next_job", fake_claim)
    monkeypatch.setattr("backend.app.jobs.worker.fail_job", fake_fail)

    worker = Worker(_SessionFactory(), handler, worker_id="worker-a")
    result = await worker.run_once()

    assert result == "retryable"
    assert calls == ["claim", "handler", "fail"]
    assert worker.metrics.claimed == 1
    assert worker.metrics.retried == 1


@pytest.mark.asyncio
async def test_worker_renews_long_running_handler_lease(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lease = _lease()
    heartbeat_calls = 0
    started = asyncio.Event()
    release = asyncio.Event()

    async def fake_claim(*_: object, **__: object) -> JobLease:
        return lease

    async def fake_heartbeat(*_: object, **__: object) -> bool:
        nonlocal heartbeat_calls
        heartbeat_calls += 1
        return True

    async def fake_complete(*_: object, **__: object) -> bool:
        return True

    async def handler(_lease: JobLease) -> None:
        started.set()
        await release.wait()

    monkeypatch.setattr("backend.app.jobs.worker.claim_next_job", fake_claim)
    monkeypatch.setattr("backend.app.jobs.worker.heartbeat_job", fake_heartbeat)
    monkeypatch.setattr("backend.app.jobs.worker.complete_job", fake_complete)

    worker = Worker(
        _SessionFactory(),
        handler,
        worker_id="worker-a",
        heartbeat_interval_seconds=0.001,
    )
    task = asyncio.create_task(worker.run_once())
    await started.wait()
    await asyncio.sleep(0.01)
    release.set()

    assert await task == "completed"
    assert heartbeat_calls >= 1
    assert worker.metrics.heartbeats >= 1
