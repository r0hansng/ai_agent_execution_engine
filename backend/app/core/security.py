"""Password hashing (Argon2id) and JWT creation/verification (HS256)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from jwt import InvalidTokenError as PyJWTInvalidTokenError

from .config import get_settings
from .exceptions import TokenError

settings = get_settings()

# Argon2id with library-chosen secure parameters (time/memory/parallelism).
_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Return an Argon2id hash for ``password``."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against an Argon2 hash; never raises for mismatch."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, ValueError, TypeError):
        return False


def create_access_token(
    subject: str | uuid.UUID,
    *,
    expires_minutes: int | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> tuple[str, int]:
    """Create a signed JWT.

    Returns the token and its lifetime in seconds.
    """
    now = datetime.now(UTC)
    minutes = settings.jwt_expire_minutes if expires_minutes is None else expires_minutes
    expires_at = now + timedelta(minutes=minutes)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    if extra_claims:
        payload.update(extra_claims)
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    expires_in = max(0, int((expires_at - now).total_seconds()))
    return token, expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT, raising :class:`TokenError` on any failure."""
    try:
        return jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={"require": ["exp", "iat", "sub"]},
        )
    except PyJWTInvalidTokenError as exc:
        # ExpiredSignatureError is a subclass of InvalidTokenError; keep the
        # message generic but distinguish expiry internally if needed later.
        raise TokenError("Invalid or expired authentication token.") from exc
