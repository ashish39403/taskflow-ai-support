"""Typed response contracts for dashboard reads."""

from datetime import datetime

from pydantic import BaseModel


class DeliveryOutcomes(BaseModel):
    pending: int = 0
    sent: int = 0
    failed: int = 0
    dry_run: int = 0
    suppressed: int = 0
    ambiguous: int = 0


class DashboardMetrics(BaseModel):
    window: dict[str, datetime]
    total_tickets: int
    ai_resolved_tickets: int
    human_resolved_tickets: int
    pending_escalations: int
    autonomous_resolution_rate: float | None
    autonomous_resolution_rate_numerator: int
    autonomous_resolution_rate_denominator: int
    processing_failures: int
    recent_delivery_outcomes: DeliveryOutcomes
    current_mode: str
    measurement_status: str
    generated_at: datetime


class ActivityTrendPoint(BaseModel):
    date: str
    total: int
    ai_resolved: int
    human_resolved: int
    escalated: int


class CategoryBreakdownPoint(BaseModel):
    category: str
    count: int


class AuditEventRead(BaseModel):
    id: str
    event_type: str
    actor_type: str
    actor_id: str | None
    created_at: datetime
    metadata: dict[str, object]


class DashboardActivity(BaseModel):
    trend: list[ActivityTrendPoint]
    by_category: list[CategoryBreakdownPoint]
    recent_activity: list[AuditEventRead]
