"""Project CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, status

from ..dependencies import Services, get_current_user, get_services
from ..schemas import ProjectCreate, ProjectOut

router = APIRouter(tags=["projects"])


@router.post(
    "/projects",
    response_model=ProjectOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new project",
)
def create_project(
    payload: ProjectCreate,
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> ProjectOut:
    """Create a new project for the authenticated user."""
    return services.projects.create(user_id=user_id, project_in=payload)


@router.get(
    "/projects",
    response_model=list[ProjectOut],
    summary="List the current user's projects",
)
def list_projects(
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> list[ProjectOut]:
    """Return all projects belonging to the authenticated user, newest first."""
    return services.projects.list_for_user(user_id=user_id)


@router.get(
    "/projects/{project_id}",
    response_model=ProjectOut,
    summary="Get a project by id",
)
def get_project(
    project_id: int = Path(..., ge=1),
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> ProjectOut:
    """Get a project, verifying the user owns it."""
    project = services.projects.get(project_id=project_id, user_id=user_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return ProjectOut(**project)


@router.patch(
    "/projects/{project_id}",
    response_model=ProjectOut,
    summary="Update a project's name or description",
)
def update_project(
    project_id: int = Path(..., ge=1),
    name: str | None = None,
    description: str | None = None,
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> ProjectOut:
    """Update a project. Only fields provided are changed."""
    project = services.projects.update(
        project_id=project_id, user_id=user_id, name=name, description=description
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return ProjectOut(**project)


@router.delete(
    "/projects/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="Delete a project and all its tasks",
)
def delete_project(
    project_id: int = Path(..., ge=1),
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> None:
    """Delete a project. All tasks and subtasks are cascade-deleted."""
    deleted = services.projects.delete(project_id=project_id, user_id=user_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")