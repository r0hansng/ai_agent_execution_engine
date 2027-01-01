"""Shared FastAPI dependencies: DB session and authenticated current user.

The engine/session factory live here; repositories receive an ``AsyncSession``
and own their short transactions. Routes/services never hold a session across
LLM or tool awaits (see engine/executor.py).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from ..core.config import get_settings
from ..core.exceptions import AuthenticationError
from ..core.security import decode_access_token
from ..llm.base import BaseLLMProvider
from ..llm.fake_provider import build_demo_fake_provider
from ..llm.openai_provider import OpenAIProvider
from ..models.user import User
from ..repositories.user_repo import UserRepository

settings = get_settings()

# Process-wide provider singleton (reuses the AsyncOpenAI connection pool).
_provider: BaseLLMProvider | None = None


def get_llm_provider() -> BaseLLMProvider:
    """Return the configured LLM provider.

    Tests override this dependency with a scripted
    :class:`FakeLLMProvider` via ``app.dependency_overrides``.
    """
    global _provider
    if _provider is None:
        # The fake provider ships with a deterministic demo brain so the full
        # stack is usable offline; tests override this dependency with scripts.
        _provider = (
            build_demo_fake_provider() if settings.llm_provider == "fake" else OpenAIProvider()
        )
    return _provider


# One engine per process; connections are pooled, not transactions.
engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    future=True,
    # Fail fast if the database is unreachable instead of hanging a request.
    connect_args={"timeout": 5},
)

async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)

# auto_error=False: missing Bearer must fall through to the auth cookie and
# then raise our own uniform-envelope 401 rather than FastAPI's default shape.
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False,
)


async def get_db() -> AsyncGenerator[AsyncSession]:
    """Yield a short-lived session and guarantee closure."""
    async with async_session_factory() as session:
        yield session


async def get_current_user(
    request: Request,
    bearer_token: str | None = Depends(oauth2_scheme),
    session: AsyncSession = Depends(get_db),
) -> User:
    """Resolve the current user from a Bearer token or the HttpOnly cookie.

    Raises 401 for missing/invalid credentials. A valid token whose user no
    longer exists is also treated as unauthenticated.
    """
    token = bearer_token
    if not token:
        token = request.cookies.get(settings.auth_cookie_name)

    if not token:
        raise AuthenticationError("Authentication required.")

    payload = decode_access_token(token)
    subject = payload.get("sub")
    if not subject:
        raise AuthenticationError("Token is missing its subject.")

    try:
        user_id = uuid.UUID(str(subject))
    except (ValueError, TypeError) as exc:
        raise AuthenticationError("Token subject is invalid.") from exc

    user = await UserRepository(session).get_by_id(user_id)
    if user is None:
        raise AuthenticationError("User account no longer exists.")
    return user


# Convenience alias for route annotations.
CurrentUser = Depends(get_current_user)
