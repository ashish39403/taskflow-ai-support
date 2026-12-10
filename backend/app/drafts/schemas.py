"""API schemas for grounded response drafts."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class DraftGenerationRequest(BaseModel):
    intent: str | None = Field(default=None, max_length=500)
    guidance: str | None = Field(default=None, max_length=1000)


class DraftRead(BaseModel):
    id: UUID
    ticket_id: UUID
    processing_run_id: UUID | None = None
    created_by_type: str
    created_by_admin_id: UUID | None = None
    body_text: str
    source_reference_ids: list[str]
    evidence: list[dict[str, object]]
    draft_status: str
    version: int
    created_at: datetime
    updated_at: datetime
    warnings: list[str]


class DraftUpdateRequest(BaseModel):
    body_text: str | None = Field(default=None, min_length=1, max_length=20000)
    draft_status: str | None = Field(default=None, pattern="^(draft|discarded)$")


class SendReplyRequest(BaseModel):
    final_body: str = Field(min_length=1, max_length=20000)
    draft_id: UUID | None = None
    idempotency_key: str = Field(min_length=8, max_length=255)
    expected_version: int | None = None


class SendReplyResult(BaseModel):
    status: str
    message_id: UUID | None = None
    delivery_attempt_id: UUID | None = None
    detail: str | None = None
