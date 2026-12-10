"""Conservative baseline classification for inbound support messages."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Classification:
    category: str
    priority: str
    confidence: float
    matched_signals: tuple[str, ...]


_RULES: tuple[tuple[str, tuple[str, ...], str], ...] = (
    (
        "security",
        ("unauthorized", "hacked", "security", "stolen", "password", "account access"),
        "Security and Privacy",
    ),
    (
        "billing",
        ("refund", "billing", "charged", "invoice", "subscription", "payment"),
        "Billing and Subscription",
    ),
    (
        "technical",
        ("error", "bug", "not working", "broken", "failed", "crash", "outage"),
        "Technical Support",
    ),
    (
        "feature",
        ("feature", "integration", "roadmap", "request", "would like"),
        "Feature Request",
    ),
    (
        "complaint",
        ("complaint", "unhappy", "disappointed", "poor service"),
        "Complaint",
    ),
    (
        "how_to",
        ("how do i", "how to", "where can i", "can i", "what is"),
        "How-to and FAQs",
    ),
)


def classify_message(subject: str | None, body: str) -> Classification:
    text = re.sub(r"\s+", " ", f"{subject or ''} {body}".lower()).strip()
    matched: list[str] = []
    category = "General Inquiry"
    for signal_group, signals, candidate in _RULES:
        group_matches = [signal for signal in signals if signal in text]
        if group_matches:
            matched.extend(f"{signal_group}:{signal}" for signal in group_matches)
            category = candidate
            break

    priority = "Medium"
    if category == "Security and Privacy" or any(
        signal in text for signal in ("urgent", "asap", "outage", "can't login", "cannot login")
    ):
        priority = "Urgent"
    elif category in {"Billing and Subscription", "Technical Support", "Complaint"}:
        priority = "High"
    elif category == "Feature Request":
        priority = "Low"

    confidence = 0.92 if matched else 0.35
    return Classification(
        category=category,
        priority=priority,
        confidence=confidence,
        matched_signals=tuple(matched[:8]),
    )
