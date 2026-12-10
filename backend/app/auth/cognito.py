"""Cognito JWT verification with a small async JWKS cache."""

import asyncio
import time
from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from fastapi import Depends, Header, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError

from backend.app.config import Settings, get_settings


@dataclass(frozen=True)
class AuthenticatedAdmin:
    subject: str
    claims: dict[str, Any]


class JwksCache:
    def __init__(self, ttl_seconds: int = 3600) -> None:
        self._ttl_seconds = ttl_seconds
        self._expires_at = 0.0
        self._keys: dict[str, dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def get_key(self, settings: Settings, kid: str) -> dict[str, Any]:
        if time.monotonic() >= self._expires_at or kid not in self._keys:
            async with self._lock:
                if time.monotonic() >= self._expires_at or kid not in self._keys:
                    async with httpx.AsyncClient(timeout=5.0) as client:
                        response = await client.get(settings.cognito_jwks_url)
                        response.raise_for_status()
                    payload = response.json()
                    keys = payload.get("keys", [])
                    self._keys = {key["kid"]: key for key in keys if "kid" in key}
                    self._expires_at = time.monotonic() + self._ttl_seconds
        try:
            return self._keys[kid]
        except KeyError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Unknown signing key"
            ) from exc


jwks_cache = JwksCache()
bearer_scheme = HTTPBearer(auto_error=False)


async def require_admin(
    authorization: str | None = Header(default=None, include_in_schema=False),
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AuthenticatedAdmin:
    """Verify an access token and the configured single-admin subject."""

    if not authorization and isinstance(credentials, HTTPAuthorizationCredentials):
        authorization = f"{credentials.scheme} {credentials.credentials}"
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
        )
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required"
        )
    if not settings.cognito_authorized_admin_sub:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured",
        )

    try:
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        if not kid:
            raise InvalidTokenError("missing kid")
        jwk = await jwks_cache.get_key(settings, kid)
        public_key = jwt.algorithms.RSAAlgorithm.from_jwk(jwk)
        claims = jwt.decode(
            token,
            key=public_key,
            algorithms=["RS256"],
            issuer=settings.cognito_issuer,
            options={"require": ["exp", "iss", "sub", "token_use"]},
            leeway=30,
        )
    except (InvalidTokenError, httpx.HTTPError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        ) from exc

    if claims.get("token_use") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type"
        )
    if claims.get("client_id") != settings.cognito_app_client_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token audience"
        )
    if claims.get("sub") != settings.cognito_authorized_admin_sub:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required"
        )
    return AuthenticatedAdmin(subject=claims["sub"], claims=claims)
