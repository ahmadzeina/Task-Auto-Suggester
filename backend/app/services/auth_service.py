"""Authentication service: user registration, login, and user lookup."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..auth import create_access_token, hash_password, verify_password
from ..database import Database
from ..logging_setup import get_logger
from ..schemas import Token, UserCreate, UserOut

logger = get_logger(__name__)


class AuthService:
    def __init__(self, database: Database) -> None:
        self._db = database

    def register(self, *, user_create: UserCreate) -> UserOut:
        """Register a new user. Raises ValueError if email already exists."""
        with self._db.connection() as connection:
            existing = connection.execute(
                "SELECT id FROM users WHERE email = ?", (user_create.email,)
            ).fetchone()
            if existing is not None:
                raise ValueError("Email already registered")

            created_at = datetime.now(UTC).isoformat(timespec="seconds")
            cursor = connection.execute(
                """
                INSERT INTO users (email, password_hash, created_at)
                VALUES (?, ?, ?)
                """,
                (user_create.email, hash_password(user_create.password), created_at),
            )
            user_id = int(cursor.lastrowid)

        logger.info("user registered: user_id=%s email=%s", user_id, user_create.email)
        return UserOut(id=user_id, email=user_create.email, created_at=created_at)

    def authenticate(self, *, email: str, password: str) -> UserOut | None:
        """Verify credentials and return the user, or None if invalid."""
        with self._db.connection() as connection:
            row = connection.execute(
                "SELECT id, email, password_hash, created_at FROM users WHERE email = ?",
                (email,),
            ).fetchone()
            if row is None:
                return None
            if not verify_password(password, row["password_hash"]):
                return None

        return UserOut(
            id=row["id"],
            email=row["email"],
            created_at=row["created_at"],
        )

    def login(self, *, user: UserOut) -> Token:
        """Create an access token for an authenticated user."""
        from ..config import load_settings

        settings = load_settings()
        token = create_access_token(subject=user.id, settings=settings)
        return Token(access_token=token, token_type="bearer")

    def get_user_by_id(self, *, user_id: int) -> UserOut | None:
        """Fetch a user by id."""
        with self._db.connection() as connection:
            row = connection.execute(
                "SELECT id, email, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            if row is None:
                return None
            return UserOut(
                id=row["id"],
                email=row["email"],
                created_at=row["created_at"],
            )