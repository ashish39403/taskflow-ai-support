"""Versioned API routes kept thin around application boundaries."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.auth.cognito import AuthenticatedAdmin, require_admin
from backend.app.config import Settings, get_settings
from backend.app.dashboard.repository import dashboard_activity, dashboard_metrics
from backend.app.dashboard.schemas import DashboardActivity, DashboardMetrics
from backend.app.db.models import AuditEvent, AutomationSetting
from backend.app.db.session import session_dependency
from backend.app.drafts.schemas import (
    DraftGenerationRequest,
    DraftRead,
    DraftUpdateRequest,
    SendReplyRequest,
    SendReplyResult,
)
from backend.app.drafts.service import (
    DraftConflictError,
    DraftNotFoundError,
    DraftProviderError,
    generate_ticket_draft,
    regenerate_ticket_draft,
    send_reply,
    update_draft,
)
from backend.app.email_delivery.service import reconcile_delivery_attempt
from backend.app.rag.grounding import GroundedAnswerService
from backend.app.rag.runtime import search_knowledge
from backend.app.rag.schemas import (
    RagAnswerResponse,
    RagCandidateRead,
    RagSearchRequest,
    RagSearchResponse,
    RagSourceReferenceRead,
)
from backend.app.tickets.repository import get_ticket, list_tickets
from backend.app.tickets.schemas import (
    TicketDetail,
    TicketPage,
    TicketSummary,
)
from backend.app.tickets.service import release_control, resolve_ticket, take_control


def _ticket_summary(ticket: object) -> TicketSummary:
    latest_message = max(
        ticket.messages,  # type: ignore[attr-defined]
        key=lambda message: message.created_at,
        default=None,
    )
    return TicketSummary(
        id=ticket.id,  # type: ignore[attr-defined]
        subject=(latest_message.subject if latest_message else None) or "(No subject)",
        customer_email=ticket.customer.email_address,  # type: ignore[attr-defined]
        customer_display_name=ticket.customer.display_name,  # type: ignore[attr-defined]
        category=ticket.category,  # type: ignore[attr-defined]
        priority=ticket.priority,  # type: ignore[attr-defined]
        state=ticket.state,  # type: ignore[attr-defined]
        processing_status=ticket.processing_status,  # type: ignore[attr-defined]
        ownership_status=ticket.ownership_status,  # type: ignore[attr-defined]
        resolution_type=ticket.resolution_type,  # type: ignore[attr-defined]
        conversation_preview=(latest_message.body_text[:240] if latest_message else None),
        created_at=ticket.created_at,  # type: ignore[attr-defined]
        updated_at=ticket.updated_at,  # type: ignore[attr-defined]
        last_activity_at=(latest_message.created_at if latest_message else ticket.updated_at),  # type: ignore[attr-defined]
    )

router = APIRouter(prefix="/api/v1")


class TicketActionRequest(BaseModel):
    reason: str | None = None


class ResolveTicketRequest(BaseModel):
    expected_version: int | None = None
    note: str | None = None


class AutomationUpdateRequest(BaseModel):
    mode: Literal["Live", "Dry Run", "Pause"]
    reason: str | None = None
    expected_version: int | None = None


class ReconcileDeliveryRequest(BaseModel):
    provider_message_id: str = Field(min_length=1, max_length=255)


def _draft_read(draft: object) -> DraftRead:
    return DraftRead(
        id=draft.id,  # type: ignore[attr-defined]
        ticket_id=draft.ticket_id,  # type: ignore[attr-defined]
        processing_run_id=None,
        created_by_type=draft.created_by_type,  # type: ignore[attr-defined]
        created_by_admin_id=draft.created_by_admin_id,  # type: ignore[attr-defined]
        body_text=draft.body_text,  # type: ignore[attr-defined]
        source_reference_ids=list(draft.source_reference_ids or []),  # type: ignore[attr-defined]
        evidence=list(draft.evidence_json or []),  # type: ignore[attr-defined]
        draft_status=draft.draft_status,  # type: ignore[attr-defined]
        version=draft.version,  # type: ignore[attr-defined]
        created_at=draft.created_at,  # type: ignore[attr-defined]
        updated_at=draft.updated_at,  # type: ignore[attr-defined]
        warnings=list(draft.warnings_json or []),  # type: ignore[attr-defined]
    )


def _draft_http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, DraftNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, DraftConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Draft providers are not ready",
    )


@router.get("/me")
async def get_me(admin: AuthenticatedAdmin = Depends(require_admin)) -> dict[str, str]:  # noqa: B008
    return {"subject": admin.subject}


@router.get("/automation")
async def get_automation(
    _admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, object]:
    configured = await session.scalar(
        select(AutomationSetting).order_by(AutomationSetting.updated_at.desc())
    )
    if configured is None:
        return {
            "id": None,
            "mode": settings.automation_mode,
            "changed_by_admin_id": None,
            "change_reason": None,
            "version": 0,
            "created_at": None,
            "updated_at": None,
        }
    return {
        "id": configured.id,
        "mode": configured.mode,
        "changed_by_admin_id": configured.changed_by_admin_id,
        "change_reason": configured.change_reason,
        "version": configured.version,
        "created_at": configured.created_at,
        "updated_at": configured.updated_at,
    }


@router.put("/automation")
async def update_automation(
    request: AutomationUpdateRequest,
    admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, object]:
    configured = await session.scalar(
        select(AutomationSetting)
        .order_by(AutomationSetting.updated_at.desc())
        .with_for_update()
    )
    if configured is None:
        configured = AutomationSetting(
            mode=settings.automation_mode,
            version=0,
        )
        session.add(configured)
        await session.flush()
    if request.expected_version is not None and request.expected_version != configured.version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Automation settings changed; refresh before updating",
        )
    configured.mode = request.mode.lower().replace(" ", "_")
    configured.change_reason = request.reason.strip()[:500] if request.reason else None
    configured.version += 1
    session.add(
        AuditEvent(
            event_type="automation_mode_changed",
            actor_type="Operator",
            actor_id=admin.subject,
            entity_type="automation_settings",
            entity_id=configured.id,
            correlation_id=str(uuid4()),
            metadata_json={"mode": configured.mode, "version": configured.version},
            created_at=datetime.now(UTC),
        )
    )
    await session.commit()
    await session.refresh(configured)
    return {
        "id": configured.id,
        "mode": configured.mode,
        "changed_by_admin_id": configured.changed_by_admin_id,
        "change_reason": configured.change_reason,
        "version": configured.version,
        "created_at": configured.created_at,
        "updated_at": configured.updated_at,
    }


@router.get("/dashboard/metrics", response_model=DashboardMetrics)
async def get_dashboard_metrics(
    _admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> DashboardMetrics:
    configured = await session.scalar(
        select(AutomationSetting).order_by(AutomationSetting.updated_at.desc())
    )
    return DashboardMetrics(
        **await dashboard_metrics(
            session,
            automation_mode=configured.mode if configured is not None else settings.automation_mode,
        )
    )


@router.get("/dashboard/activity", response_model=DashboardActivity)
async def get_dashboard_activity(
    _admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
) -> DashboardActivity:
    return DashboardActivity(**await dashboard_activity(session))


@router.get("/tickets", response_model=TicketPage)
async def list_ticket_reads(
    _admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    state: str | None = Query(default=None, min_length=1, max_length=32),
    category: str | None = Query(default=None, max_length=64),
    priority: str | None = Query(default=None, max_length=16),
    resolution_type: str | None = Query(default=None, max_length=16),
    processing_status: str | None = Query(default=None, max_length=32),
    q: str | None = Query(default=None, max_length=200),
    sort: str = Query(default="updated_at_desc", max_length=32),
) -> TicketPage:
    tickets, total = await list_tickets(
        session,
        limit=limit,
        offset=offset,
        state=state,
        category=category,
        priority=priority,
        resolution_type=resolution_type,
        processing_status=processing_status,
        query=q,
        sort=sort,
    )
    return TicketPage(
        items=[_ticket_summary(ticket) for ticket in tickets],
        limit=limit,
        offset=offset,
        total=total,
    )


@router.get("/tickets/{ticket_id}", response_model=TicketDetail)
async def get_ticket_read(
    ticket_id: UUID,
    _admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
) -> TicketDetail:
    ticket = await get_ticket(session, ticket_id)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found",
        )
    return TicketDetail.model_validate(ticket)


async def _commit_ticket_action(
    session: AsyncSession,
    ticket_id: UUID,
    action,
    admin: AuthenticatedAdmin,
    **kwargs: object,
) -> TicketDetail:
    await action(session, ticket_id=ticket_id, actor_id=admin.subject, **kwargs)
    await session.commit()
    updated = await get_ticket(session, ticket_id)
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return TicketDetail.model_validate(updated)


@router.post("/tickets/{ticket_id}/take-control", response_model=TicketDetail)
async def take_ticket_control(
    ticket_id: UUID,
    request: TicketActionRequest | None = None,
    admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
) -> TicketDetail:
    return await _commit_ticket_action(
        session,
        ticket_id,
        take_control,
        admin,
        reason=request.reason if request else None,
    )


@router.post("/tickets/{ticket_id}/release-control", response_model=TicketDetail)
async def release_ticket_control(
    ticket_id: UUID,
    request: TicketActionRequest | None = None,
    admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
) -> TicketDetail:
    return await _commit_ticket_action(
        session,
        ticket_id,
        release_control,
        admin,
        reason=request.reason if request else None,
    )


@router.post("/tickets/{ticket_id}/resolve", response_model=TicketDetail)
async def resolve_ticket_action(
    ticket_id: UUID,
    request: ResolveTicketRequest | None = None,
    admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
) -> TicketDetail:
    return await _commit_ticket_action(
        session,
        ticket_id,
        resolve_ticket,
        admin,
        expected_version=request.expected_version if request else None,
        note=request.note if request else None,
    )


@router.post("/tickets/{ticket_id}/drafts", response_model=DraftRead)
async def generate_draft_action(
    ticket_id: UUID,
    request: DraftGenerationRequest | None = None,
    admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> DraftRead:
    try:
        draft = await generate_ticket_draft(
            session,
            settings,
            ticket_id,
            admin=admin,
            intent=request.intent if request else None,
            guidance=request.guidance if request else None,
        )
    except (DraftNotFoundError, DraftConflictError, DraftProviderError) as exc:
        raise _draft_http_error(exc) from exc
    return _draft_read(draft)


@router.post("/drafts/{draft_id}/regenerate", response_model=DraftRead)
async def regenerate_draft_action(
    draft_id: UUID,
    request: DraftGenerationRequest | None = None,
    admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> DraftRead:
    try:
        draft = await regenerate_ticket_draft(
            session,
            settings,
            draft_id,
            admin=admin,
            guidance=request.guidance if request else None,
        )
    except (DraftNotFoundError, DraftConflictError, DraftProviderError) as exc:
        raise _draft_http_error(exc) from exc
    return _draft_read(draft)


@router.patch("/drafts/{draft_id}", response_model=DraftRead)
async def update_draft_action(
    draft_id: UUID,
    request: DraftUpdateRequest,
    admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
) -> DraftRead:
    try:
        draft = await update_draft(
            session,
            draft_id,
            admin=admin,
            body_text=request.body_text,
            draft_status=request.draft_status,
        )
    except (DraftNotFoundError, DraftConflictError) as exc:
        raise _draft_http_error(exc) from exc
    return _draft_read(draft)


@router.post("/tickets/{ticket_id}/replies", response_model=SendReplyResult)
async def send_reply_action(
    ticket_id: UUID,
    request: SendReplyRequest,
    admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> SendReplyResult:
    try:
        reply = await send_reply(
            session,
            settings,
            ticket_id,
            admin=admin,
            final_body=request.final_body,
            draft_id=request.draft_id,
            idempotency_key=request.idempotency_key,
            expected_version=request.expected_version,
        )
    except (DraftNotFoundError, DraftConflictError) as exc:
        raise _draft_http_error(exc) from exc
    return SendReplyResult(
        status=reply.status,
        message_id=reply.message_id,
        delivery_attempt_id=reply.delivery_attempt_id,
        detail=reply.detail,
    )


@router.post("/delivery-attempts/{attempt_id}/reconcile")
async def reconcile_delivery_action(
    attempt_id: UUID,
    request: ReconcileDeliveryRequest,
    _admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
) -> dict[str, str | None]:
    try:
        result = await reconcile_delivery_attempt(
            session,
            attempt_id,
            provider_message_id=request.provider_message_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Delivery attempt not found",
        )
    return {
        "status": result.status,
        "attempt_id": result.attempt_id,
        "message_id": result.message_id,
        "provider_message_id": result.provider_message_id,
    }


@router.get("/escalations", response_model=TicketPage)
async def list_escalation_reads(
    _admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    session: AsyncSession = Depends(session_dependency),  # noqa: B008
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    priority: str | None = Query(default=None, max_length=16),
    q: str | None = Query(default=None, max_length=200),
    sort: str = Query(default="priority_desc", max_length=32),
) -> TicketPage:
    """Return the operator escalation queue using the shared ticket contract."""

    tickets, total = await list_tickets(
        session,
        limit=limit,
        offset=offset,
        state="escalated",
        priority=priority,
        query=q,
        sort=sort,
    )
    return TicketPage(
        items=[_ticket_summary(ticket) for ticket in tickets],
        limit=limit,
        offset=offset,
        total=total,
    )


@router.post("/rag/search", response_model=RagSearchResponse)
async def search_rag(
    request: RagSearchRequest,
    _admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> RagSearchResponse:
    """Read-only RAG inspection endpoint; it never generates or sends email."""

    try:
        result = await search_knowledge(
            settings,
            request.query,
            top_k=request.top_k,
            metadata_filter=request.metadata_filter,
            customer_safe_only=not request.include_internal,
        )
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAG provider is not ready for retrieval",
        ) from exc
    return RagSearchResponse(
        original_query=result.plan.original,
        normalized_query=result.plan.normalized,
        rewrite_required=result.plan.rewrite_required,
        candidates=[
            RagCandidateRead(
                chunk_id=candidate.chunk_id,
                text=candidate.text,
                source_id=str(candidate.metadata.get("document_id", "")),
                section=str(candidate.metadata.get("section_heading", "")),
                document_version=str(candidate.metadata.get("document_version", "")),
                rank=candidate.rank,
                fused_score=candidate.fused_score,
                rerank_score=candidate.rerank_score,
            )
            for candidate in result.reranked.candidates
        ],
        sources=[
            RagSourceReferenceRead(
                source_id=reference.source_id,
                chunk_id=reference.chunk_id,
                source_file=reference.source_file,
                section=reference.section,
                document_version=reference.document_version,
                rank=reference.rank,
            )
            for reference in result.context.source_references
        ],
        reranker_fallback=result.reranked.used_fallback,
        reranker_fallback_reason=result.reranked.fallback_reason,
        insufficient_evidence=not result.context.has_evidence,
        generated_at=datetime.now(UTC),
    )


@router.post("/rag/answer", response_model=RagAnswerResponse)
async def answer_rag(
    request: RagSearchRequest,
    _admin: AuthenticatedAdmin = Depends(require_admin),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> RagAnswerResponse:
    """Generate a grounded draft only; this endpoint has no delivery side effect."""

    try:
        result = await search_knowledge(
            settings,
            request.query,
            top_k=request.top_k,
            metadata_filter=request.metadata_filter,
            customer_safe_only=not request.include_internal,
        )
        draft = await GroundedAnswerService.from_settings(settings).generate(
            result.context
        )
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Grounded answer provider is not ready",
        ) from exc
    return RagAnswerResponse(
        original_query=result.plan.original,
        normalized_query=result.plan.normalized,
        answer=draft.answer,
        abstained=draft.abstained,
        reason=draft.reason,
        source_references=[
            RagSourceReferenceRead(
                source_id=reference.source_id,
                chunk_id=reference.chunk_id,
                source_file=reference.source_file,
                section=reference.section,
                document_version=reference.document_version,
                rank=reference.rank,
            )
            for reference in result.context.source_references
            if reference.chunk_id in set(draft.source_references)
        ],
        generated_at=datetime.now(UTC),
    )
