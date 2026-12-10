"""Lazy Gmail API client construction."""

from typing import Any

from backend.app.config import Settings


class GmailConfigurationError(RuntimeError):
    """Raised when Gmail synchronization lacks required credentials."""


def build_gmail_service(settings: Settings) -> Any:
    """Build a Gmail client without making a mailbox call during import."""

    required = {
        "GOOGLE_CLIENT_ID": settings.google_client_id,
        "GOOGLE_CLIENT_SECRET": settings.google_client_secret,
        "GOOGLE_REFRESH_TOKEN": settings.google_refresh_token,
    }
    missing = [name for name, value in required.items() if not value]
    if not settings.gmail_support_email:
        missing.append("GMAIL_SUPPORT_EMAIL")
    if missing:
        raise GmailConfigurationError(
            "Gmail configuration is incomplete: " + ", ".join(missing)
        )

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    credentials = Credentials(
        token=None,
        refresh_token=settings.google_refresh_token.get_secret_value(),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret.get_secret_value(),
        scopes=["https://www.googleapis.com/auth/gmail.modify"],
    )
    return build("gmail", "v1", credentials=credentials, cache_discovery=False)
