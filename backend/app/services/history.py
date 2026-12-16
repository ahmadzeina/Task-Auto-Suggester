"""Persistent recommendation history.

Every successful suggestion request is stored with its ranked results so the
dashboard and history view can show real, previously generated results.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ..database import Database
from ..engine.engine import Suggestion
from ..logging_setup import get_logger
from .feedback import utc_now

logger = get_logger(__name__)


class HistoryService:
    def __init__(self, database: Database, *, page_size: int = 20) -> None:
        self._db = database
        self.page_size = page_size

    def record(
        self,
        *,
        task: str,
        top_k: int,
        threshold: float,
        suggestions: Sequence[Suggestion],
        latency_ms: float,
    ) -> int:
        avg_score = (
            round(sum(suggestion.score for suggestion in suggestions) / len(suggestions), 6)
            if suggestions
            else None
        )
        created_at = utc_now()
        with self._db.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO recommendation_runs
                    (task, top_k, threshold, result_count, avg_score, latency_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (task, top_k, threshold, len(suggestions), avg_score, latency_ms, created_at),
            )
            run_id = int(cursor.lastrowid)
            connection.executemany(
                """
                INSERT INTO recommendation_items
                    (run_id, rank, task, score, base_score, adjustment)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        run_id,
                        suggestion.rank,
                        suggestion.task,
                        suggestion.score,
                        suggestion.base_score,
                        suggestion.adjustment,
                    )
                    for suggestion in suggestions
                ],
            )
        logger.debug("stored recommendation run %s with %s items", run_id, len(suggestions))
        return run_id

    def list_runs(self, limit: int, offset: int) -> dict[str, Any]:
        with self._db.connection() as connection:
            total = int(connection.execute("SELECT COUNT(*) FROM recommendation_runs").fetchone()[0])
            rows = connection.execute(
                """
                SELECT id, task, top_k, threshold, result_count, avg_score, latency_ms, created_at
                FROM recommendation_runs
                ORDER BY id DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()

            run_ids = [row["id"] for row in rows]
            previews: dict[int, list[str]] = {run_id: [] for run_id in run_ids}
            if run_ids:
                placeholders = ",".join("?" for _ in run_ids)
                preview_rows = connection.execute(
                    f"""
                    SELECT run_id, task
                    FROM recommendation_items
                    WHERE run_id IN ({placeholders}) AND rank <= 3
                    ORDER BY run_id DESC, rank ASC
                    """,
                    tuple(run_ids),
                ).fetchall()
                for preview in preview_rows:
                    previews[int(preview["run_id"])].append(preview["task"])

        items = [
            {
                "run_id": int(row["id"]),
                "task": row["task"],
                "top_k": int(row["top_k"]),
                "threshold": float(row["threshold"]),
                "result_count": int(row["result_count"]),
                "avg_score": float(row["avg_score"]) if row["avg_score"] is not None else None,
                "latency_ms": float(row["latency_ms"]),
                "created_at": row["created_at"],
                "preview": previews.get(int(row["id"]), []),
            }
            for row in rows
        ]
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    def get_run(self, run_id: int) -> dict[str, Any] | None:
        with self._db.connection() as connection:
            row = connection.execute(
                """
                SELECT id, task, top_k, threshold, result_count, avg_score, latency_ms, created_at
                FROM recommendation_runs WHERE id = ?
                """,
                (run_id,),
            ).fetchone()
            if row is None:
                return None
            items = connection.execute(
                """
                SELECT rank, task, score, base_score, adjustment
                FROM recommendation_items
                WHERE run_id = ?
                ORDER BY rank ASC
                """,
                (run_id,),
            ).fetchall()

        return {
            "run_id": int(row["id"]),
            "task": row["task"],
            "top_k": int(row["top_k"]),
            "threshold": float(row["threshold"]),
            "result_count": int(row["result_count"]),
            "avg_score": float(row["avg_score"]) if row["avg_score"] is not None else None,
            "latency_ms": float(row["latency_ms"]),
            "created_at": row["created_at"],
            "preview": [item["task"] for item in items[:3]],
            "suggestions": [
                {
                    "rank": int(item["rank"]),
                    "task": item["task"],
                    "score": float(item["score"]),
                    "base_score": float(item["base_score"]),
                    "adjustment": float(item["adjustment"]),
                }
                for item in items
            ],
        }

    def activity(self) -> dict[str, Any]:
        with self._db.connection() as connection:
            runs = connection.execute(
                """
                SELECT COUNT(*) AS runs, COALESCE(SUM(result_count), 0) AS suggestions,
                       AVG(avg_score) AS avg_score, MAX(created_at) AS last_run_at
                FROM recommendation_runs
                """
            ).fetchone()
            feedback = connection.execute(
                """
                SELECT COUNT(*) AS total,
                       COALESCE(SUM(feedback_type = 'relevant'), 0) AS relevant,
                       COALESCE(SUM(feedback_type = 'irrelevant'), 0) AS irrelevant
                FROM feedback
                """
            ).fetchone()

        return {
            "runs": int(runs["runs"]),
            "suggestions": int(runs["suggestions"]),
            "feedback": int(feedback["total"]),
            "relevant": int(feedback["relevant"]),
            "irrelevant": int(feedback["irrelevant"]),
            "avg_score": round(float(runs["avg_score"]), 4) if runs["avg_score"] is not None else None,
            "last_run_at": runs["last_run_at"],
        }
