"""Deterministic routing and safety policy for the M6 baseline."""

from dataclasses import dataclass

from .classification import Classification


@dataclass(frozen=True)
class RoutingDecision:
    route: str
    reason_code: str
    reason_detail: str
    autonomous_eligible: bool


def route_message(
    classification: Classification,
    *,
    has_attachments: bool,
    automation_mode: str,
) -> RoutingDecision:
    if has_attachments:
        return RoutingDecision(
            route="escalate",
            reason_code="attachment_dependent",
            reason_detail="Attachment-dependent requests require human review in V1.",
            autonomous_eligible=False,
        )
    if classification.category == "Security and Privacy":
        return RoutingDecision(
            route="escalate",
            reason_code="sensitive_security_privacy",
            reason_detail="Security and privacy requests require identity and authority checks.",
            autonomous_eligible=False,
        )
    if classification.category == "Billing and Subscription":
        return RoutingDecision(
            route="escalate",
            reason_code="refund_or_billing_dispute",
            reason_detail="Account-specific billing and refund decisions require authorized review.",
            autonomous_eligible=False,
        )
    if classification.confidence < 0.60:
        return RoutingDecision(
            route="escalate",
            reason_code="uncertain_classification",
            reason_detail="Classification confidence is below the autonomous-routing threshold.",
            autonomous_eligible=False,
        )
    if automation_mode.lower() == "pause":
        return RoutingDecision(
            route="hold",
            reason_code="automation_paused",
            reason_detail="Automation is paused; no automatic processing is started.",
            autonomous_eligible=False,
        )
    return RoutingDecision(
        route="process",
        reason_code="routine_request",
        reason_detail="Routine request passed the deterministic routing gates.",
        autonomous_eligible=automation_mode.lower() == "live",
    )
