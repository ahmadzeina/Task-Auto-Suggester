"""Task and subtask CRUD service."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..database import Database
from ..logging_setup import get_logger
from ..schemas import SubtaskCreate, SubtaskOut, TaskCreate, TaskOut, TaskUpdate

logger = get_logger(__name__)


class TaskService:
    def __init__(self, database: Database) -> None:
        self._db = database

    # --------------------------------------------------------------- tasks
    def create(
        self,
        *,
        user_id: int,
        project_id: int,
        task_in: TaskCreate,
    ) -> TaskOut | None:
        """Create a new task in a project. Verifies project ownership."""
        now = datetime.now(UTC).isoformat(timespec="seconds")
        with self._db.connection() as connection:
            project = connection.execute(
                "SELECT id FROM projects WHERE id = ? AND user_id = ?",
                (project_id, user_id),
            ).fetchone()
            if project is None:
                return None

            cursor = connection.execute(
                """
                INSERT INTO tasks
                    (project_id, parent_task_id, title, status, priority,
                     due_date, source, engine_score, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, 'manual', NULL, ?, ?)
                """,
                (
                    project_id,
                    task_in.parent_task_id,
                    task_in.title,
                    task_in.status,
                    task_in.priority,
                    task_in.due_date,
                    now,
                    now,
                ),
            )
            task_id = int(cursor.lastrowid)

        logger.info("task created: task_id=%s project_id=%s", task_id, project_id)
        return self.get(task_id=task_id, user_id=user_id)

    def get(self, *, task_id: int, user_id: int) -> TaskOut | None:
        """Get a task by id, verifying project ownership."""
        with self._db.connection() as connection:
            row = connection.execute(
                """
                SELECT t.id, t.project_id, t.parent_task_id, t.title, t.status,
                       t.priority, t.due_date, t.source, t.engine_score,
                       t.created_at, t.updated_at,
                       (SELECT COUNT(*) FROM subtasks s WHERE s.task_id = t.id) AS subtask_count
                FROM tasks t
                JOIN projects p ON p.id = t.project_id
                WHERE t.id = ? AND p.user_id = ?
                """,
                (task_id, user_id),
            ).fetchone()
            if row is None:
                return None
            return self._row_to_out(row)

    def list_for_project(
        self, *, project_id: int, user_id: int, status: str | None = None
    ) -> list[TaskOut]:
        """List tasks in a project, optionally filtered by status."""
        with self._db.connection() as connection:
            project = connection.execute(
                "SELECT id FROM projects WHERE id = ? AND user_id = ?",
                (project_id, user_id),
            ).fetchone()
            if project is None:
                return []

            if status:
                rows = connection.execute(
                    """
                    SELECT t.id, t.project_id, t.parent_task_id, t.title, t.status,
                           t.priority, t.due_date, t.source, t.engine_score,
                           t.created_at, t.updated_at,
                           (SELECT COUNT(*) FROM subtasks s WHERE s.task_id = t.id) AS subtask_count
                    FROM tasks t
                    WHERE t.project_id = ? AND t.status = ?
                    ORDER BY t.created_at DESC
                    """,
                    (project_id, status),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT t.id, t.project_id, t.parent_task_id, t.title, t.status,
                           t.priority, t.due_date, t.source, t.engine_score,
                           t.created_at, t.updated_at,
                           (SELECT COUNT(*) FROM subtasks s WHERE s.task_id = t.id) AS subtask_count
                    FROM tasks t
                    WHERE t.project_id = ?
                    ORDER BY t.created_at DESC
                    """,
                    (project_id,),
                ).fetchall()

        return [self._row_to_out(row) for row in rows]

    def update(
        self,
        *,
        task_id: int,
        user_id: int,
        task_in: TaskUpdate,
    ) -> TaskOut | None:
        """Update a task's fields."""
        now = datetime.now(UTC).isoformat(timespec="seconds")
        with self._db.connection() as connection:
            row = connection.execute(
                """
                SELECT t.id FROM tasks t
                JOIN projects p ON p.id = t.project_id
                WHERE t.id = ? AND p.user_id = ?
                """,
                (task_id, user_id),
            ).fetchone()
            if row is None:
                return None

            updates: list[str] = ["updated_at = ?"]
            params: list[Any] = [now]
            if task_in.title is not None:
                updates.append("title = ?")
                params.append(task_in.title)
            if task_in.status is not None:
                updates.append("status = ?")
                params.append(task_in.status)
            if task_in.priority is not None:
                updates.append("priority = ?")
                params.append(task_in.priority)
            if task_in.due_date is not None:
                updates.append("due_date = ?")
                params.append(task_in.due_date)
            if task_in.parent_task_id is not None:
                updates.append("parent_task_id = ?")
                params.append(task_in.parent_task_id)
            params.append(task_id)

            connection.execute(
                f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?",
                tuple(params),
            )

        return self.get(task_id=task_id, user_id=user_id)

    def delete(self, *, task_id: int, user_id: int) -> bool:
        """Delete a task and its subtasks. Returns True if deleted."""
        with self._db.connection() as connection:
            cursor = connection.execute(
                """
                DELETE FROM tasks WHERE id = ? AND project_id IN (
                    SELECT id FROM projects WHERE user_id = ?
                )
                """,
                (task_id, user_id),
            )
            return cursor.rowcount > 0

    # ------------------------------------------------------------- subtasks
    def create_subtask(
        self,
        *,
        user_id: int,
        task_id: int,
        subtask_in: SubtaskCreate,
    ) -> SubtaskOut | None:
        """Create a subtask under a task. Verifies task ownership."""
        now = datetime.now(UTC).isoformat(timespec="seconds")
        with self._db.connection() as connection:
            task = connection.execute(
                """
                SELECT t.id FROM tasks t
                JOIN projects p ON p.id = t.project_id
                WHERE t.id = ? AND p.user_id = ?
                """,
                (task_id, user_id),
            ).fetchone()
            if task is None:
                return None

            cursor = connection.execute(
                """
                INSERT INTO subtasks
                    (task_id, title, status, source, engine_score, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    subtask_in.title,
                    subtask_in.status,
                    subtask_in.source,
                    subtask_in.engine_score,
                    now,
                    now,
                ),
            )
            subtask_id = int(cursor.lastrowid)

        logger.info("subtask created: subtask_id=%s task_id=%s", subtask_id, task_id)
        return self.get_subtask(subtask_id=subtask_id, user_id=user_id)

    def get_subtask(self, *, subtask_id: int, user_id: int) -> SubtaskOut | None:
        """Get a subtask by id, verifying task ownership."""
        with self._db.connection() as connection:
            row = connection.execute(
                """
                SELECT s.id, s.task_id, s.title, s.status, s.source,
                       s.engine_score, s.created_at, s.updated_at
                FROM subtasks s
                JOIN tasks t ON t.id = s.task_id
                JOIN projects p ON p.id = t.project_id
                WHERE s.id = ? AND p.user_id = ?
                """,
                (subtask_id, user_id),
            ).fetchone()
            if row is None:
                return None
            return SubtaskOut(
                id=row["id"],
                task_id=row["task_id"],
                title=row["title"],
                status=row["status"],
                source=row["source"],
                engine_score=row["engine_score"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )

    def list_subtasks(
        self, *, task_id: int, user_id: int
    ) -> list[SubtaskOut]:
        """List all subtasks for a task."""
        with self._db.connection() as connection:
            task = connection.execute(
                """
                SELECT t.id FROM tasks t
                JOIN projects p ON p.id = t.project_id
                WHERE t.id = ? AND p.user_id = ?
                """,
                (task_id, user_id),
            ).fetchone()
            if task is None:
                return []

            rows = connection.execute(
                """
                SELECT id, task_id, title, status, source, engine_score,
                       created_at, updated_at
                FROM subtasks
                WHERE task_id = ?
                ORDER BY created_at ASC
                """,
                (task_id,),
            ).fetchall()

        return [
            SubtaskOut(
                id=row["id"],
                task_id=row["task_id"],
                title=row["title"],
                status=row["status"],
                source=row["source"],
                engine_score=row["engine_score"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
            for row in rows
        ]

    def update_subtask(
        self,
        *,
        subtask_id: int,
        user_id: int,
        title: str | None = None,
        status: str | None = None,
        source: str | None = None,
        engine_score: float | None = None,
    ) -> SubtaskOut | None:
        """Update a subtask's fields."""
        now = datetime.now(UTC).isoformat(timespec="seconds")
        with self._db.connection() as connection:
            row = connection.execute(
                """
                SELECT s.id FROM subtasks s
                JOIN tasks t ON t.id = s.task_id
                JOIN projects p ON p.id = t.project_id
                WHERE s.id = ? AND p.user_id = ?
                """,
                (subtask_id, user_id),
            ).fetchone()
            if row is None:
                return None

            updates: list[str] = ["updated_at = ?"]
            params: list[Any] = [now]
            if title is not None:
                updates.append("title = ?")
                params.append(title)
            if status is not None:
                updates.append("status = ?")
                params.append(status)
            if source is not None:
                updates.append("source = ?")
                params.append(source)
            if engine_score is not None:
                updates.append("engine_score = ?")
                params.append(engine_score)
            params.append(subtask_id)

            connection.execute(
                f"UPDATE subtasks SET {', '.join(updates)} WHERE id = ?",
                tuple(params),
            )

        return self.get_subtask(subtask_id=subtask_id, user_id=user_id)

    def delete_subtask(self, *, subtask_id: int, user_id: int) -> bool:
        """Delete a subtask. Returns True if deleted."""
        with self._db.connection() as connection:
            cursor = connection.execute(
                """
                DELETE FROM subtasks WHERE id = ? AND task_id IN (
                    SELECT t.id FROM tasks t
                    JOIN projects p ON p.id = t.project_id
                    WHERE p.user_id = ?
                )
                """,
                (subtask_id, user_id),
            )
            return cursor.rowcount > 0

    # ----------------------------------------------------------- helpers
    @staticmethod
    def _row_to_out(row: Any) -> TaskOut:
        return TaskOut(
            id=row["id"],
            project_id=row["project_id"],
            parent_task_id=row["parent_task_id"],
            title=row["title"],
            status=row["status"],
            priority=row["priority"],
            due_date=row["due_date"],
            source=row["source"],
            engine_score=row["engine_score"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            subtask_count=int(row["subtask_count"]),
        )