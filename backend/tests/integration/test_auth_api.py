"""Integration tests for /api/v1/auth/* against real PostgreSQL."""

from __future__ import annotations

import uuid

import pytest

from app.core.security import create_access_token

REGISTER_PATH = "/api/v1/auth/register"
LOGIN_PATH = "/api/v1/auth/login"
LOGOUT_PATH = "/api/v1/auth/logout"
ME_PATH = "/api/v1/auth/me"

PASSWORD = "Password123!"


def _email(prefix: str = "user") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.com"


async def test_register_returns_201_token_and_sets_cookie(client) -> None:
    email = _email("alice")
    response = await client.post(REGISTER_PATH, json={"email": email, "password": PASSWORD})

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["expires_in"] > 0
    assert body["user"]["email"] == email
    assert uuid.UUID(body["user"]["id"])
    assert "created_at" in body["user"]

    set_cookie = response.headers.get("set-cookie", "")
    assert "access_token=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie


async def test_register_normalizes_email_case_and_spaces(client) -> None:
    response = await client.post(
        REGISTER_PATH,
        json={"email": "  Bob.Example@EMAIL.COM  ", "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    assert response.json()["user"]["email"] == "bob.example@email.com"

    # Login with a differently-cased email still works.
    login = await client.post(
        LOGIN_PATH,
        json={"email": "bob.example@email.com", "password": PASSWORD},
    )
    assert login.status_code == 200


async def test_register_duplicate_email_conflicts(client) -> None:
    email = _email("dup")
    payload = {"email": email, "password": PASSWORD}

    first = await client.post(REGISTER_PATH, json=payload)
    assert first.status_code == 201

    second = await client.post(REGISTER_PATH, json=payload)
    assert second.status_code == 409
    body = second.json()
    assert body["code"] == "EMAIL_ALREADY_EXISTS"
    assert set(body.keys()) == {"code", "message", "request_id"}


async def test_register_rejects_short_password_and_bad_email(client) -> None:
    short_pw = await client.post(REGISTER_PATH, json={"email": _email(), "password": "short"})
    assert short_pw.status_code == 422
    assert short_pw.json()["code"] == "VALIDATION_ERROR"

    bad_email = await client.post(
        REGISTER_PATH, json={"email": "not-an-email", "password": PASSWORD}
    )
    assert bad_email.status_code == 422


async def test_login_success_and_bad_password(client) -> None:
    email = _email("login")
    await client.post(REGISTER_PATH, json={"email": email, "password": PASSWORD})

    ok = await client.post(LOGIN_PATH, json={"email": email, "password": PASSWORD})
    assert ok.status_code == 200
    assert ok.json()["access_token"]

    bad = await client.post(LOGIN_PATH, json={"email": email, "password": "WrongPassword9!"})
    assert bad.status_code == 401
    assert bad.json()["code"] == "INVALID_CREDENTIALS"


async def test_login_unknown_email_returns_same_401(client) -> None:
    response = await client.post(LOGIN_PATH, json={"email": _email("ghost"), "password": PASSWORD})
    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"


async def test_me_with_bearer_token(client) -> None:
    email = _email("bearer")
    registered = await client.post(REGISTER_PATH, json={"email": email, "password": PASSWORD})
    token = registered.json()["access_token"]

    me = await client.get(ME_PATH, headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == email


async def test_me_with_cookie(client) -> None:
    email = _email("cookie")
    # The same client stores and resends the auth cookie automatically.
    await client.post(REGISTER_PATH, json={"email": email, "password": PASSWORD})

    me = await client.get(ME_PATH)
    assert me.status_code == 200
    assert me.json()["email"] == email


async def test_me_without_credentials_is_401(client) -> None:
    response = await client.get(ME_PATH)
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


async def test_me_with_garbage_bearer_is_401(client) -> None:
    response = await client.get(ME_PATH, headers={"Authorization": "Bearer not-a-valid-token"})
    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_TOKEN"


async def test_me_with_expired_token_is_401(client) -> None:
    expired, _ = create_access_token(uuid.uuid4(), expires_minutes=-1)
    response = await client.get(ME_PATH, headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_TOKEN"


async def test_logout_clears_cookie_and_ends_session(client) -> None:
    email = _email("logout")
    await client.post(REGISTER_PATH, json={"email": email, "password": PASSWORD})

    # Cookie is currently valid.
    assert (await client.get(ME_PATH)).status_code == 200

    logout = await client.post(LOGOUT_PATH)
    assert logout.status_code == 204
    assert logout.content == b""

    # Cookie jar should have dropped the cookie.
    after = await client.get(ME_PATH)
    assert after.status_code == 401


@pytest.mark.parametrize("scheme", ["bearer", "cookie"])
async def test_user_id_in_token_matches_database(client, scheme: str) -> None:
    email = _email("idcheck")
    registered = await client.post(REGISTER_PATH, json={"email": email, "password": PASSWORD})
    user_id = registered.json()["user"]["id"]

    if scheme == "bearer":
        token = registered.json()["access_token"]
        me = await client.get(ME_PATH, headers={"Authorization": f"Bearer {token}"})
    else:
        me = await client.get(ME_PATH)

    assert me.status_code == 200
    assert me.json()["id"] == user_id
