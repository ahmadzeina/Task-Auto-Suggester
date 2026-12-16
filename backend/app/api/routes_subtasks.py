"""Subtask CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, status

from ..dependencies import Services, get_current_user, get_services
from ..schemas import SubtaskCreate, SubtaskOut , SubtaskUpdate  

router = APIRouter(tags=["subtasks"])


@router.post(
    "/tasks/{task_id}/subtasks",
    response_model=SubtaskOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a subtask under a task",
)
def create_subtask(
    task_id: int = Path(..., ge=1),
    payload: SubtaskCreate = ...,
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> SubtaskOut:
    """Add a new subtask to a task the user owns."""
    subtask = services.tasks.create_subtask(
        user_id=user_id, task_id=task_id, subtask_in=payload
    )
    if subtask is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return subtask


@router.get(
    "/tasks/{task_id}/subtasks",
    response_model=list[SubtaskOut],
    summary="List subtasks for a task",
)
def list_subtasks(
    task_id: int = Path(..., ge=1),
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> list[SubtaskOut]:
    """Return all subtasks for a task."""
    return services.tasks.list_subtasks(task_id=task_id, user_id=user_id)


@router.get(
    "/subtasks/{subtask_id}",
    response_model=SubtaskOut,
    summary="Get a subtask by id",
)
def get_subtask(
    subtask_id: int = Path(..., ge=1),
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> SubtaskOut:
    """Get a subtask, verifying the user owns its parent task's project."""
    subtask = services.tasks.get_subtask(subtask_id=subtask_id, user_id=user_id)
    if subtask is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subtask not found")
    return subtask


@router.patch(
    "/subtasks/{subtask_id}",
    response_model=SubtaskOut,
    summary="Update a subtask",
)
def update_subtask(
    payload: SubtaskUpdate,
    subtask_id: int = Path(..., ge=1),
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> SubtaskOut:
    """Update fields on a subtask. Only provided fields are changed."""
    subtask = services.tasks.update_subtask(
        subtask_id=subtask_id,
        user_id=user_id,
        title=payload.title,
        status=payload.status,
        source=payload.source,
        engine_score=payload.engine_score,
    )
    if subtask is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subtask not found")
    return subtask


@router.delete(
    "/subtasks/{subtask_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="Delete a subtask",
)
def delete_subtask(
    subtask_id: int = Path(..., ge=1),
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> None:
    """Delete a subtask."""
    deleted = services.tasks.delete_subtask(subtask_id=subtask_id, user_id=user_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subtask not found")