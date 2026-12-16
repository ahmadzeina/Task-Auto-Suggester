from __future__ import annotations

import json
from pathlib import Path

from app.database import Database
from app.engine import make_pair_key
from app.services import FeedbackService


def _service(tmp_path: Path, *, max_adjustment: float = 0.5) -> FeedbackService:
    database = Database(tmp_path / "test.db")
    database.initialize()
    return FeedbackService(
        database,
        step=0.05,
        max_adjustment=max_adjustment,
        legacy_dir=tmp_path / "legacy",
    )


def test_adjustment_accumulates_and_is_capped(tmp_path: Path):
    service = _service(tmp_path, max_adjustment=0.1)

    first = service.submit(
        original_task="Implement user API",
        suggested_task="Develop user API",
        feedback_type="relevant",
    )
    second = service.submit(
        original_task="Implement user API",
        suggested_task="Develop user API",
        feedback_type="relevant",
    )

    assert first["adjustment"] == 0.05
    assert second["adjustment"] == 0.1
    assert service.adjustments() == {
        make_pair_key("Implement user API", "Develop user API"): 0.1
    }

    for _ in range(3):
        capped = service.submit(
            original_task="Implement user API",
            suggested_task="Develop user API",
            feedback_type="relevant",
        )
    assert capped["adjustment"] == 0.1


def test_negative_feedback_lowers_adjustment(tmp_path: Path):
    service = _service(tmp_path)
    service.submit(
        original_task="Task A",
        suggested_task="Task B",
        feedback_type="relevant",
        comment="good",
    )
    result = service.submit(
        original_task="Task A",
        suggested_task="Task B",
        feedback_type="irrelevant",
    )
    assert result["adjustment"] == 0.0
    stats = service.stats()
    assert stats["total_feedback"] == 2
    assert stats["relevant_count"] == 1
    assert stats["irrelevant_count"] == 1
    assert stats["top_feedback_pairs"][0]["count"] == 2
    assert stats["top_feedback_pairs"][0]["original_task"] == "Task A"
    assert stats["top_feedback_pairs"][0]["suggested_task"] == "Task B"
    assert stats["adjustments"][0]["original_task"] == "Task A"
    assert stats["adjustments"][0]["suggested_task"] == "Task B"


def test_legacy_files_are_migrated_with_normalized_keys(tmp_path: Path):
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    (legacy / "feedback.json").write_text(
        json.dumps(
            [
                {
                    "original_task": "Prepare for Team Meetings",
                    "suggested_task": "Facilitate cross-team alignment meeting",
                    "feedback_type": "relevant",
                    "timestamp": "2025-07-20T20:18:24",
                }
            ]
        ),
        encoding="utf-8",
    )
    (legacy / "adjustments.json").write_text(
        json.dumps({"Facilitate cross-team alignment meeting||Prepare for Team Meetings": 0.05}),
        encoding="utf-8",
    )

    service = _service(tmp_path)
    service.migrate_legacy_files()

    expected_key = make_pair_key("Prepare for Team Meetings", "Facilitate cross-team alignment meeting")
    assert service.adjustments() == {expected_key: 0.05}
    assert service.stats()["total_feedback"] == 1

    # Importing twice must not duplicate data.
    service.migrate_legacy_files()
    assert service.stats()["total_feedback"] == 1


def test_existing_case_sensitive_adjustment_keys_are_repaired(tmp_path: Path):
    database = Database(tmp_path / "repair.db")
    database.initialize()
    with database.connection() as connection:
        connection.execute(
            "INSERT INTO adjustments (pair_key, delta, updated_at) VALUES (?, ?, ?)",
            (
                "Facilitate cross-team alignment meeting||prepare for team meetings",
                0.05,
                "2025-07-20T20:18:24",
            ),
        )

    service = FeedbackService(database, step=0.05, max_adjustment=0.5)
    service.migrate_legacy_files()

    assert service.adjustments() == {
        make_pair_key("prepare for team meetings", "Facilitate cross-team alignment meeting"): 0.05
    }
