"""Explicit worker failure classes used for retry policy."""


class RetryableJobError(RuntimeError):
    """A bounded failure that may be retried."""

    code = "RETRYABLE_FAILURE"


class PermanentJobError(RuntimeError):
    """A failure that should go to manual review/dead letter."""

    code = "PERMANENT_FAILURE"
