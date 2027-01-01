"""Unit tests for password hashing and JWT handling."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import jwt
import pytest

from app.core.config import get_settings
from app.core.exceptions import TokenError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

settings = get_settings()


def test_hash_and_verify_password() -> None:
    password = "Correct-Horse-Battery-42"
    hashed = hash_password(password)
    assert hashed != password
    assert hashed.startswith("$argon2id$")
    assert verify_password(password, hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_hash_is_salted() -> None:
    assert hash_password("same-secret") != hash_password("same-secret")


def test_verify_handles_garbage_hash() -> None:
    assert verify_password("anything", "not-an-argon2-hash") is False


def test_jwt_roundtrip_contains_claims() -> None:
    user_id = uuid.uuid4()
    token, expires_in = create_access_token(user_id)

    assert token.count(".") == 2
    assert expires_in > 0

    payload = decode_access_token(token)
    assert payload["sub"] == str(user_id)
    assert payload["iss"] == settings.jwt_issuer
    assert payload["aud"] == settings.jwt_audience
    assert "exp" in payload and "iat" in payload


def test_decode_rejects_garbage_token() -> None:
    with pytest.raises(TokenError):
        decode_access_token("this.is.not.a.valid.jwt")


def test_decode_rejects_expired_token() -> None:
    token, _ = create_access_token(uuid.uuid4(), expires_minutes=-1)
    with pytest.raises(TokenError):
        decode_access_token(token)


def test_decode_rejects_wrong_audience() -> None:
    now = datetime.now(UTC)
    payload = {
        "sub": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(now.timestamp()) + 3600,
        "iss": settings.jwt_issuer,
        "aud": "some-other-audience",
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    with pytest.raises(TokenError):
        decode_access_token(token)


def test_decode_rejects_wrong_signature() -> None:
    token, _ = create_access_token(uuid.uuid4())
    # Re-sign/tamper by appending characters to the signature segment.
    tampered = token[:-2] + ("aa" if not token.endswith("aa") else "bb")
    with pytest.raises(TokenError):
        decode_access_token(tampered)
