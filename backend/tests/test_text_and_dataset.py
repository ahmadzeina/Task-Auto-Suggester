from __future__ import annotations

import csv
from pathlib import Path

import pytest
from app.engine import TextPreprocessor, load_dataset, make_pair_key, normalize_text


def test_normalize_text_collapses_and_casefolds():
    assert normalize_text("  Schedule   Weekly TEAM sync ") == "schedule weekly team sync"
    assert normalize_text("\n\t") == ""


def test_pair_key_is_symmetric_and_normalized():
    assert make_pair_key("Task A", "task a") == make_pair_key("TASK A", " Task  A ")
    assert make_pair_key("Implement user API", "Develop user API").split("||") == [
        "develop user api",
        "implement user api",
    ]


def test_preprocess_removes_stop_words_and_lemmatizes(base_settings):
    preprocessor = TextPreprocessor(base_settings.spacy_model)
    processed = preprocessor.preprocess("Scheduling the weekly team sync")
    assert "the" not in processed.split()
    assert "scheduling" not in processed.split()
    assert "schedule" in processed
    assert "weekly" in processed


def test_preprocess_falls_back_to_normalized_text(base_settings):
    preprocessor = TextPreprocessor(base_settings.spacy_model)
    assert preprocessor.preprocess("the and of") == "the and of"
    assert preprocessor.preprocess("!!! ... ???") == "!!! ... ???"


def test_preprocess_many_aligns_results(base_settings):
    preprocessor = TextPreprocessor(base_settings.spacy_model)
    results = preprocessor.preprocess_many(["Schedule the weekly sync", "", "Implement user API"])
    assert results[0].startswith("schedule")
    assert results[1] == ""
    assert "implement" in results[2]


def _write_csv(path: Path, rows: list[str]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["task"])
        for row in rows:
            writer.writerow([row])
    return path


def test_load_dataset_deduplicates_and_drops_empty_rows(tmp_path: Path):
    path = _write_csv(tmp_path / "tasks.csv", ["Task A", " task a ", "", "Task B"])
    records, stats = load_dataset(path)
    assert [record.task for record in records] == ["Task A", "Task B"]
    assert stats.rows_read == 4
    assert stats.tasks == 2
    assert stats.duplicates_removed == 1
    assert stats.empty_removed == 1


def test_load_dataset_requires_task_column(tmp_path: Path):
    path = tmp_path / "bad.csv"
    path.write_text("name\nsomething\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_dataset(path)


def test_load_dataset_missing_file(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_dataset(tmp_path / "missing.csv")
