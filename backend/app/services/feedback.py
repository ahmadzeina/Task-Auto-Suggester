"""Feedback storage, score adjustments and aggregate statistics.

Feedback is stored persistently in SQLite. Each submission also nudges the
score adjustment for that exact (task, suggestion) pair, which the engine adds
to the cosine similarity before thresholding and ranking. Feedback therefore
influences the ranking of the pairs it was given for; it does not retrain the
embedding model.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..database import Database
from ..engine.text import make_pair_key
from ..logging_setup import get_logger

logger = get_logger(__name__)


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _pair_tasks(pair_key: str) -> list[str]:
    return [part for part in pair_key.split("||") if part]


class FeedbackService:
    def __init__(
        self,
        database: Database,
        *,
        step: float = 0.05,
        max_adjustment: float = 0.5,
        legacy_dir: Path | None = None,
    ) -> None:
        self._db = database
        self._step = step
        self._max = max_adjustment
        self._legacy_dir = legacy_dir

    # ----------------------------------------------------------------- import
    def migrate_legacy_files(self) -> None:
        """Import the old ``feedback.json`` / ``adjustments.json`` data once."""

        if self._legacy_dir is None:
            # Nothing to import, but existing databases may still need repair.
            self._repair_adjustment_keys()
            return
        feedback_path = self._legacy_dir / "feedback.json"
        adjustments_path = self._legacy_dir / "adjustments.json"

        def read_legacy_json(path, default):
            try:
                raw = path.read_bytes()

                # Support UTF-16 files with a byte-order mark and normal UTF-8 files.
                if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
                    content = raw.decode("utf-16")
                else:
                    content = raw.decode("utf-8-sig")

                return json.loads(content)

            except (OSError, UnicodeError, json.JSONDecodeError):
                logger.warning("could not read legacy JSON file %s", path)
                return default

        with self._db.connection() as connection:
            feedback_empty = connection.execute("SELECT COUNT(*) FROM feedback").fetchone()[0] == 0
            adjustments_empty = (
                connection.execute("SELECT COUNT(*) FROM adjustments").fetchone()[0] == 0
            )

        imported_feedback = 0
        imported_adjustments = 0

        if feedback_empty and feedback_path.exists():
            entries = read_legacy_json(feedback_path, [])

            if isinstance(entries, list):
                with self._db.connection() as connection:
                    for entry in entries:
                        if not isinstance(entry, dict):
                            continue
                        original = str(entry.get("original_task", "")).strip()
                        suggested = str(entry.get("suggested_task", "")).strip()
                        feedback_type = str(entry.get("feedback_type", "")).strip()
                        if not original or not suggested or feedback_type not in {
                            "relevant",
                            "irrelevant",
                        }:
                            continue
                        connection.execute(
                            """
                            INSERT INTO feedback
                                (original_task, suggested_task, pair_key, feedback_type,
                                 comment, run_id, rank, created_at)
                            VALUES (?, ?, ?, ?, ?, NULL, NULL, ?)
                            """,
                            (
                                original,
                                suggested,
                                make_pair_key(original, suggested),
                                feedback_type,
                                entry.get("comment"),
                                str(entry.get("timestamp") or utc_now()),
                            ),
                        )
                        imported_feedback += 1

        if adjustments_empty and adjustments_path.exists():
            adjustments = read_legacy_json(adjustments_path, {})
            if isinstance(adjustments, dict):
                with self._db.connection() as connection:
                    for raw_key, delta in adjustments.items():
                        parts = [part for part in str(raw_key).split("||") if part.strip()]
                        if len(parts) != 2:
                            continue
                        try:
                            value = float(delta)
                        except (TypeError, ValueError):
                            continue
                        # Rebuild the key with the same normalisation the live
                        # engine uses, otherwise legacy mixed-case pairs would
                        # never match a query.
                        pair_key = make_pair_key(parts[0], parts[1])
                        connection.execute(
                            "INSERT OR REPLACE INTO adjustments (pair_key, delta, updated_at) VALUES (?, ?, ?)",
                            (pair_key, max(-self._max, min(self._max, value)), utc_now()),
                        )
                        imported_adjustments += 1

        if imported_feedback or imported_adjustments:
            logger.info(
                "migrated legacy data: %s feedback rows, %s adjustments",
                imported_feedback,
                imported_adjustments,
            )

        self._repair_adjustment_keys()

    def _repair_adjustment_keys(self) -> None:
        """Re-key adjustments written with the old case-sensitive pair format.

        The original code built keys from raw task text, so a stored pair could
        never match the normalised key used by the live engine. This is
        idempotent and also repairs databases created by earlier versions.
        """

        with self._db.connection() as connection:
            rows = connection.execute("SELECT pair_key, delta, updated_at FROM adjustments").fetchall()
        repairs = 0
        for row in rows:
            parts = [part for part in row["pair_key"].split("||") if part.strip()]
            if len(parts) != 2:
                continue
            normalised = make_pair_key(parts[0], parts[1])
            if normalised == row["pair_key"]:
                continue
            with self._db.connection() as connection:
                existing = connection.execute(
                    "SELECT delta FROM adjustments WHERE pair_key = ?", (normalised,)
                ).fetchone()
                combined = float(row["delta"]) + (float(existing["delta"]) if existing else 0.0)
                combined = max(-self._max, min(self._max, combined))
                connection.execute(
                    "INSERT OR REPLACE INTO adjustments (pair_key, delta, updated_at) VALUES (?, ?, ?)",
                    (normalised, combined, row["updated_at"]),
                )
                connection.execute("DELETE FROM adjustments WHERE pair_key = ?", (row["pair_key"],))
            repairs += 1
        if repairs:
            logger.info("normalised %s legacy adjustment keys", repairs)

    # -------------------------------------------------------------- mutations
    def submit(
        self,
        *,
        original_task: str,
        suggested_task: str,
        feedback_type: str,
        comment: str | None = None,
        run_id: int | None = None,
        rank: int | None = None,
    ) -> dict[str, Any]:
        created_at = utc_now()
        pair_key = make_pair_key(original_task, suggested_task)
        step = self._step if feedback_type == "relevant" else -self._step

        with self._db.connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO feedback
                    (original_task, suggested_task, pair_key, feedback_type,
                     comment, run_id, rank, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    original_task,
                    suggested_task,
                    pair_key,
                    feedback_type,
                    comment,
                    run_id,
                    rank,
                    created_at,
                ),
            )
            feedback_id = int(cursor.lastrowid)

            row = connection.execute(
                "SELECT delta FROM adjustments WHERE pair_key = ?", (pair_key,)
            ).fetchone()
            current = float(row["delta"]) if row else 0.0
            updated = max(-self._max, min(self._max, current + step))
            connection.execute(
                """
                INSERT INTO adjustments (pair_key, delta, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(pair_key) DO UPDATE SET delta = excluded.delta,
                                                    updated_at = excluded.updated_at
                """,
                (pair_key, updated, created_at),
            )

        logger.info(
            "feedback stored: type=%s pair=%s adjustment=%.2f", feedback_type, pair_key, updated
        )
        return {
            "id": feedback_id,
            "original_task": original_task,
            "suggested_task": suggested_task,
            "feedback_type": feedback_type,
            "comment": comment,
            "run_id": run_id,
            "rank": rank,
            "created_at": created_at,
            "adjustment": updated,
        }

    # ---------------------------------------------------------------- queries
    def adjustments(self) -> dict[str, float]:
        with self._db.connection() as connection:
            rows = connection.execute("SELECT pair_key, delta FROM adjustments").fetchall()
        return {row["pair_key"]: float(row["delta"]) for row in rows}

    def recent(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._db.connection() as connection:
            rows = connection.execute(
                """
                SELECT id, original_task, suggested_task, feedback_type, comment,
                       run_id, rank, created_at
                FROM feedback
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def stats(self) -> dict[str, Any]:
        with self._db.connection() as connection:
            totals = connection.execute(
                """
                SELECT COUNT(*) AS total,
                       COALESCE(SUM(feedback_type = 'relevant'), 0) AS relevant,
                       COALESCE(SUM(feedback_type = 'irrelevant'), 0) AS irrelevant
                FROM feedback
                """
            ).fetchone()
            pairs = connection.execute(
                """
                SELECT f.pair_key, COUNT(*) AS count,
                       (SELECT original_task FROM feedback x
                        WHERE x.pair_key = f.pair_key ORDER BY x.id DESC LIMIT 1) AS original_task,
                       (SELECT suggested_task FROM feedback x
                        WHERE x.pair_key = f.pair_key ORDER BY x.id DESC LIMIT 1) AS suggested_task
                FROM feedback f
                GROUP BY f.pair_key
                ORDER BY count DESC, MAX(f.created_at) DESC
                LIMIT 5
                """
            ).fetchall()
            adjustments = connection.execute(
                """
                SELECT a.pair_key, a.delta, a.updated_at,
                       (SELECT original_task FROM feedback f
                        WHERE f.pair_key = a.pair_key ORDER BY f.id DESC LIMIT 1) AS original_task,
                       (SELECT suggested_task FROM feedback f
                        WHERE f.pair_key = a.pair_key ORDER BY f.id DESC LIMIT 1) AS suggested_task
                FROM adjustments a
                ORDER BY ABS(a.delta) DESC, a.updated_at DESC
                LIMIT 10
                """
            ).fetchall()

        total = int(totals["total"])
        relevant = int(totals["relevant"])
        irrelevant = int(totals["irrelevant"])
        return {
            "total_feedback": total,
            "relevant_count": relevant,
            "irrelevant_count": irrelevant,
            "useful_rate": round(relevant / total, 4) if total else 0.0,
            "top_feedback_pairs": [
                {
                    "tasks": _pair_tasks(row["pair_key"]),
                    "count": int(row["count"]),
                    "original_task": row["original_task"],
                    "suggested_task": row["suggested_task"],
                }
                for row in pairs
            ],
            "adjustments": [
                {
                    "tasks": _pair_tasks(row["pair_key"]),
                    "delta": round(float(row["delta"]), 4),
                    "updated_at": row["updated_at"],
                    "original_task": row["original_task"],
                    "suggested_task": row["suggested_task"],
                }
                for row in adjustments
            ],
        }
