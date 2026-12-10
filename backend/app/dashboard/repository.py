"""Database-backed dashboard aggregations.

The repository deliberately reports measured counts only. It does not infer
AI success from processing status, and it keeps empty datasets explicit.
"""

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.db.models import AuditEvent, EmailDeliveryAttempt, Ticket


def _window(from_date: datetime | None, to_date: datetime | None) -> tuple[datetime, datetime]:
    now = datetime.now(UTC)
    end = to_date or now
    start = from_date or (end - timedelta(days=7))
    if start > end:
        raise ValueError("dashboard window start must not be after end")
    return start, end


async def dashboard_metrics(
    session: AsyncSession,
    *,
    automation_mode: str,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> dict[str, object]:
    start, end = _window(from_date, to_date)
    window_filter = (Ticket.created_at >= start, Ticket.created_at <= end)

    async def count(*extra: object) -> int:
        result = await session.scalar(
            select(func.count(Ticket.id)).where(*window_filter, *extra)
        )
        return int(result or 0)

    total = await count()
    ai_resolved = await count(
        Ticket.state == "resolved", Ticket.resolution_type == "ai"
    )
    human_resolved = await count(
        Ticket.state == "resolved", Ticket.resolution_type == "human"
    )
    pending_escalations = await count(Ticket.state == "escalated")
    processing_failures = await count(Ticket.processing_status == "failed")
    denominator = ai_resolved + human_resolved
    delivery_rows = await session.execute(
        select(EmailDeliveryAttempt.status, func.count(EmailDeliveryAttempt.id))
        .where(
            EmailDeliveryAttempt.created_at >= start,
            EmailDeliveryAttempt.created_at <= end,
        )
        .group_by(EmailDeliveryAttempt.status)
    )
    delivery_outcomes = {
        "pending": 0,
        "sent": 0,
        "failed": 0,
        "dry_run": 0,
        "suppressed": 0,
        "ambiguous": 0,
    }
    for status, amount in delivery_rows.all():
        if status in delivery_outcomes:
            delivery_outcomes[status] = int(amount)

    return {
        "window": {"from": start, "to": end},
        "total_tickets": total,
        "ai_resolved_tickets": ai_resolved,
        "human_resolved_tickets": human_resolved,
        "pending_escalations": pending_escalations,
        "autonomous_resolution_rate": (
            ai_resolved / denominator if denominator else None
        ),
        "autonomous_resolution_rate_numerator": ai_resolved,
        "autonomous_resolution_rate_denominator": denominator,
        "processing_failures": processing_failures,
        "recent_delivery_outcomes": delivery_outcomes,
        "current_mode": {
            "live": "Live",
            "pause": "Pause",
            "dry_run": "Dry Run",
        }.get(automation_mode.lower(), "Dry Run"),
        "measurement_status": "measured",
        "generated_at": datetime.now(UTC),
    }


async def dashboard_activity(
    session: AsyncSession,
    *,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> dict[str, object]:
    start, end = _window(from_date, to_date)
    result = await session.execute(
        select(Ticket)
        .where(Ticket.created_at >= start, Ticket.created_at <= end)
        .options(selectinload(Ticket.messages))
    )
    tickets = list(result.unique().scalars().all())

    trend_by_day: dict[date, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "ai_resolved": 0, "human_resolved": 0, "escalated": 0}
    )
    categories: Counter[str] = Counter()
    for ticket in tickets:
        day = ticket.created_at.date()
        point = trend_by_day[day]
        point["total"] += 1
        if ticket.state == "escalated":
            point["escalated"] += 1
        if ticket.state == "resolved" and ticket.resolution_type == "ai":
            point["ai_resolved"] += 1
        if ticket.state == "resolved" and ticket.resolution_type == "human":
            point["human_resolved"] += 1
        categories[ticket.category or "Uncategorized"] += 1

    events = await session.execute(
        select(AuditEvent).where(
            AuditEvent.created_at >= start,
            AuditEvent.created_at <= end,
        ).order_by(AuditEvent.created_at.desc()).limit(20)
    )
    recent_activity = [
        {
            "id": str(event.id),
            "event_type": event.event_type,
            "actor_type": event.actor_type,
            "actor_id": event.actor_id,
            "created_at": event.created_at,
            "metadata": event.metadata_json,
        }
        for event in events.scalars().all()
    ]
    return {
        "trend": [
            {"date": day.isoformat(), **trend_by_day[day]}
            for day in sorted(trend_by_day)
        ],
        "by_category": [
            {"category": category, "count": count}
            for category, count in categories.most_common()
        ],
        "recent_activity": recent_activity,
    }
