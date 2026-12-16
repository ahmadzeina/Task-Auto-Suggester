"""Task CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from ..dependencies import Services, get_current_user, get_services
from ..schemas import TaskCreate, TaskOut, TaskUpdate

router = APIRouter(tags=["tasks"])


@router.post(
    "/projects/{project_id}/tasks",
    response_model=TaskOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a task in a project",
)
def create_task(
    project_id: int = Path(..., ge=1),
    payload: TaskCreate = ...,
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> TaskOut:
    """Add a new task to a project the user owns."""
    task = services.tasks.create(user_id=user_id, project_id=project_id, task_in=payload)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return task


@router.get(
    "/projects/{project_id}/tasks",
    response_model=list[TaskOut],
    summary="List tasks in a project",
)
def list_tasks(
    project_id: int = Path(..., ge=1),
    status: str | None = Query(default=None, pattern="^(todo|in_progress|done)$"),
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> list[TaskOut]:
    """Return all tasks in a project, optionally filtered by status."""
    return services.tasks.list_for_project(
        project_id=project_id, user_id=user_id, status=status
    )


@router.get(
    "/tasks/{task_id}",
    response_model=TaskOut,
    summary="Get a task by id",
)
def get_task(
    task_id: int = Path(..., ge=1),
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> TaskOut:
    """Get a task, verifying the user owns its project."""
    task = services.tasks.get(task_id=task_id, user_id=user_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@router.patch(
    "/tasks/{task_id}",
    response_model=TaskOut,
    summary="Update a task",
)
def update_task(
    task_id: int = Path(..., ge=1),
    payload: TaskUpdate = ...,
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> TaskOut:
    """Update fields on a task. Only provided fields are changed."""
    task = services.tasks.update(task_id=task_id, user_id=user_id, task_in=payload)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@router.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
    summary="Delete a task and its subtasks",
)
def delete_task(
    task_id: int = Path(..., ge=1),
    user_id: int = Depends(get_current_user),
    services: Services = Depends(get_services),
) -> None:
    """Delete a task. All its subtasks are cascade-deleted."""
    deleted = services.tasks.delete(task_id=task_id, user_id=user_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")