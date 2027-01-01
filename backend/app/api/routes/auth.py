"""Authentication endpoints: register, login, logout, current user."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.config import get_settings
from ...models.user import User
from ...schemas.auth import AuthResponse, UserCreate, UserLogin, UserOut
from ...services.auth_service import AuthService
from ..deps import get_current_user, get_db

router = APIRouter(prefix="/auth", tags=["auth"])

settings = get_settings()


def _set_auth_cookie(response: Response, token: str, expires_in: int) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        max_age=expires_in,
        httponly=True,
        secure=settings.cookie_secure_effective,
        samesite=settings.cookie_samesite,
        path="/",
    )


def _clear_auth_cookie(response: Response) -> None:
    # Match the attributes used when setting so browsers remove the cookie.
    response.delete_cookie(
        key=settings.auth_cookie_name,
        path="/",
        secure=settings.cookie_secure_effective,
        httponly=True,
        samesite=settings.cookie_samesite,
    )


@router.post("/register", response_model=AuthResponse, status_code=201)
async def register(
    payload: UserCreate,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Create an account and immediately sign the user in."""
    service = AuthService(session)
    user = await service.register(payload)
    token, expires_in = service.issue_token(user)
    _set_auth_cookie(response, token, expires_in)
    return AuthResponse(
        user=UserOut.model_validate(user),
        access_token=token,
        expires_in=expires_in,
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: UserLogin,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Verify credentials and return a token + auth cookie."""
    service = AuthService(session)
    user = await service.authenticate(payload.email, payload.password)
    token, expires_in = service.issue_token(user)
    _set_auth_cookie(response, token, expires_in)
    return AuthResponse(
        user=UserOut.model_validate(user),
        access_token=token,
        expires_in=expires_in,
    )


@router.post("/logout", status_code=204)
async def logout(response: Response) -> None:
    """Clear the auth cookie. Safe to call when already logged out."""
    _clear_auth_cookie(response)
    return


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)) -> User:
    """Return the currently authenticated user's summary."""
    return current_user
