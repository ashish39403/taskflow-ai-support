from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from backend.app.auth.cognito import jwks_cache, require_admin
from backend.app.config import Settings


def _jwk(private_key: Any, kid: str) -> dict[str, str]:
    numbers = private_key.public_key().public_numbers()
    encode = lambda value: jwt.utils.base64url_encode(value.to_bytes((value.bit_length() + 7) // 8, "big")).decode()
    return {
        "kty": "RSA",
        "kid": kid,
        "use": "sig",
        "alg": "RS256",
        "n": encode(numbers.n),
        "e": encode(numbers.e),
    }


def _token(private_key: Any, *, sub: str, client_id: str, token_use: str = "access") -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": sub,
            "client_id": client_id,
            "token_use": token_use,
            "iss": "https://cognito-idp.ap-south-1.amazonaws.com/pool",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )


@pytest.mark.asyncio
async def test_cognito_access_token_claims_are_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    settings = Settings(
        cognito_region="ap-south-1",
        cognito_user_pool_id="pool",
        cognito_app_client_id="client",
        cognito_authorized_admin_sub="admin-sub",
    )

    async def fake_get_key(_settings: Settings, _kid: str) -> dict[str, str]:
        return _jwk(private_key, "test-key")

    monkeypatch.setattr(jwks_cache, "get_key", fake_get_key)
    result = await require_admin(
        authorization="Bearer "
        + _token(private_key, sub="admin-sub", client_id="client"),
        settings=settings,
    )

    assert result.subject == "admin-sub"


@pytest.mark.asyncio
async def test_cognito_rejects_wrong_token_type(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    settings = Settings(
        cognito_region="ap-south-1",
        cognito_user_pool_id="pool",
        cognito_app_client_id="client",
        cognito_authorized_admin_sub="admin-sub",
    )

    async def fake_get_key(_settings: Settings, _kid: str) -> dict[str, str]:
        return _jwk(private_key, "test-key")

    monkeypatch.setattr(jwks_cache, "get_key", fake_get_key)
    with pytest.raises(Exception, match="Invalid token type"):
        await require_admin(
            authorization="Bearer "
            + _token(
                private_key,
                sub="admin-sub",
                client_id="client",
                token_use="id",
            ),
            settings=settings,
        )
