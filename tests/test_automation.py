from backend.app.automation.classification import classify_message
from backend.app.automation.policy import route_message


def test_classification_normalizes_routine_billing_signal() -> None:
    result = classify_message("Refund request", "I was charged twice this month.")

    assert result.category == "Billing and Subscription"
    assert result.priority == "High"
    assert result.confidence > 0.9


def test_sensitive_and_attachment_requests_escalate() -> None:
    security = classify_message("Unauthorized access", "My account was hacked.")
    attachment = classify_message("Screenshot", "Please inspect this file.")

    security_decision = route_message(
        security, has_attachments=False, automation_mode="dry_run"
    )
    attachment_decision = route_message(
        attachment, has_attachments=True, automation_mode="dry_run"
    )

    assert security_decision.reason_code == "sensitive_security_privacy"
    assert attachment_decision.reason_code == "attachment_dependent"
    assert not security_decision.autonomous_eligible
    assert not attachment_decision.autonomous_eligible


def test_low_confidence_and_pause_never_process() -> None:
    uncertain = classify_message("Hello", "I need help.")
    uncertain_decision = route_message(
        uncertain, has_attachments=False, automation_mode="dry_run"
    )
    routine = classify_message("How do I create a project?", "Please share the steps.")
    paused_decision = route_message(
        routine, has_attachments=False, automation_mode="pause"
    )

    assert uncertain_decision.reason_code == "uncertain_classification"
    assert paused_decision.reason_code == "automation_paused"
    assert uncertain_decision.route != "process"
    assert paused_decision.route != "process"


def test_routine_dry_run_is_processable_but_not_autonomous_send() -> None:
    routine = classify_message("How to use timeline view", "What are the steps?")

    decision = route_message(
        routine, has_attachments=False, automation_mode="dry_run"
    )

    assert decision.route == "process"
    assert decision.reason_code == "routine_request"
    assert not decision.autonomous_eligible


def test_routine_live_is_autonomous_eligible_after_policy_gates() -> None:
    routine = classify_message("How to use timeline view", "What are the steps?")

    decision = route_message(
        routine, has_attachments=False, automation_mode="live"
    )

    assert decision.route == "process"
    assert decision.autonomous_eligible
