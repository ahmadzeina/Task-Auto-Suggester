"""Project CRUD service."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..database import Database
from ..logging_setup import get_logger
from ..schemas import ProjectCreate, ProjectOut

logger = get_logger(__name__)


class ProjectService:
    def __init__(self, database: Database) -> None:
        self._db = database

    def create(self, *, user_id: int, project_in: ProjectCreate) -> ProjectOut:
        """Create a new project for a user."""
        now = datetime.now(UTC).isoformat(timespec="seconds")
        with self._db.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO projects (user_id, name, description, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, project_in.name, project_in.description, now, now),
            )
            project_id = int(cursor.lastrowid)

        logger.info("project created: project_id=%s user_id=%s", project_id, user_id)
        return ProjectOut(
            id=project_id,
            user_id=user_id,
            name=project_in.name,
            description=project_in.description,
            created_at=now,
            updated_at=now,
            task_count=0,
        )

    def list_for_user(self, *, user_id: int) -> list[ProjectOut]:
        """List all projects belonging to a user, newest first."""
        with self._db.connection() as connection:
            rows = connection.execute(
                """
                SELECT p.id, p.user_id, p.name, p.description, p.created_at, p.updated_at,
                       COUNT(t.id) AS task_count
                FROM projects p
                LEFT JOIN tasks t ON t.project_id = p.id
                WHERE p.user_id = ?
                GROUP BY p.id
                ORDER BY p.updated_at DESC
                """,
                (user_id,),
            ).fetchall()

        return [
            ProjectOut(
                id=row["id"],
                user_id=row["user_id"],
                name=row["name"],
                description=row["description"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                task_count=int(row["task_count"]),
            )
            for row in rows
        ]

    def get(self, *, project_id: int, user_id: int) -> dict[str, Any] | None:
        """Get a project by id, verifying ownership."""
        with self._db.connection() as connection:
            row = connection.execute(
                """
                SELECT p.id, p.user_id, p.name, p.description, p.created_at, p.updated_at,
                       COUNT(t.id) AS task_count
                FROM projects p
                LEFT JOIN tasks t ON t.project_id = p.id
                WHERE p.id = ? AND p.user_id = ?
                GROUP BY p.id
                """,
                (project_id, user_id),
            ).fetchone()
            if row is None:
                return None
            return {
                "id": row["id"],
                "user_id": row["user_id"],
                "name": row["name"],
                "description": row["description"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "task_count": int(row["task_count"]),
            }

    def update(
        self, *, project_id: int, user_id: int, name: str | None = None, description: str | None = None
    ) -> dict[str, Any] | None:
        """Update a project's name and/or description."""
        now = datetime.now(UTC).isoformat(timespec="seconds")
        with self._db.connection() as connection:
            row = connection.execute(
                "SELECT id FROM projects WHERE id = ? AND user_id = ?",
                (project_id, user_id),
            ).fetchone()
            if row is None:
                return None

            updates: list[str] = ["updated_at = ?"]
            params: list[Any] = [now]
            if name is not None:
                updates.append("name = ?")
                params.append(name)
            if description is not None:
                updates.append("description = ?")
                params.append(description)
            params.append(project_id)

            connection.execute(
                f"UPDATE projects SET {', '.join(updates)} WHERE id = ?",
                tuple(params),
            )

        return self.get(project_id=project_id, user_id=user_id)

    def delete(self, *, project_id: int, user_id: int) -> bool:
        """Delete a project and all its tasks/subtasks. Returns True if deleted."""
        with self._db.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM projects WHERE id = ? AND user_id = ?",
                (project_id, user_id),
            )
            return cursor.rowcount > 0