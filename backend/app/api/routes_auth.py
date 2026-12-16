"""Authentication endpoints: register, login, and current user."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from ..dependencies import Services, get_current_user, get_services
from ..schemas import Token, UserCreate, UserOut

router = APIRouter(tags=["auth"])


@router.post(
    "/auth/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
def register(
    payload: UserCreate,
    services: Services = Depends(get_services),
) -> UserOut:
    """Create a new user account with email and password."""
    try:
        return services.auth.register(user_create=payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post(
    "/auth/login",
    response_model=Token,
    summary="Log in and receive a JWT access token",
)
def login(
    payload: UserCreate,
    services: Services = Depends(get_services),
) -> Token:
    """Authenticate with email and password, returning an access token."""
    user = services.auth.authenticate(email=payload.email, password=payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return services.auth.login(user=user)


@router.get(
    "/auth/me",
    response_model=UserOut,
    summary="Get the current authenticated user",
)
def me(
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> UserOut:
    """Return the current user profile. Requires a valid Bearer token."""
    user = services.auth.get_user_by_id(user_id=user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user