"""Authentication business logic: registration, credential checks, tokens."""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from ..core.exceptions import EmailAlreadyExistsError, InvalidCredentialsError
from ..core.security import create_access_token, hash_password, verify_password
from ..models.user import User
from ..repositories.user_repo import UserRepository
from ..schemas.auth import UserCreate

# A valid Argon2 hash used to spend comparable time on unknown-email logins,
# reducing user-enumeration timing signal.
_DUMMY_HASH = hash_password("dummy-password-timing-equalization")


def normalize_email(email: str) -> str:
    """Normalize emails to stripped lowercase for storage/lookup."""
    return email.strip().lower()


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)

    async def register(self, data: UserCreate) -> User:
        email = normalize_email(data.email)
        if await self.users.get_by_email(email) is not None:
            raise EmailAlreadyExistsError("A user with this email already exists.")

        user = User(email=email, password_hash=hash_password(data.password))
        await self.users.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def authenticate(self, email: str, password: str) -> User:
        normalized = normalize_email(email)
        user = await self.users.get_by_email(normalized)

        if user is None:
            # Run a real verification to keep timing roughly comparable.
            verify_password(password, _DUMMY_HASH)
            raise InvalidCredentialsError("Invalid email or password.")

        if not verify_password(password, user.password_hash):
            raise InvalidCredentialsError("Invalid email or password.")

        return user

    @staticmethod
    def issue_token(user: User) -> tuple[str, int]:
        return create_access_token(user.id)

    @staticmethod
    def token_subject(user_id: uuid.UUID) -> str:
        return str(user_id)
