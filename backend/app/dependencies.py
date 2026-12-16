"""Shared service container and FastAPI dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .auth import decode_token
from .config import Settings
from .database import Database
from .engine import TaskSuggestionEngine
from .services import (
    AuthService,
    FeedbackService,
    HistoryService,
    ProjectService,
    RecommendationService,
    TaskService,
)

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(slots=True)
class Services:
    settings: Settings
    database: Database
    engine: TaskSuggestionEngine | None
    engine_error: str | None
    feedback: FeedbackService
    history: HistoryService
    recommendations: RecommendationService | None
    auth: AuthService
    projects: ProjectService
    tasks: TaskService


def get_services(request: Request) -> Services:
    return request.app.state.services


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    services: Annotated[Services, Depends(get_services)],
) -> int:
    """Extract and validate the current user id from a Bearer JWT token.

    Returns the user id, or raises 401 if no valid token is provided.
    """
    if credentials is None:
        from fastapi.exceptions import HTTPException

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(credentials.credentials, services.settings)
        user_id = int(payload.get("sub", "0"))
    except Exception:
        from fastapi.exceptions import HTTPException

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user_id < 1:
        from fastapi.exceptions import HTTPException

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user_id
