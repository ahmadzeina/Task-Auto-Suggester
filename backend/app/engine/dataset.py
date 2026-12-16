"""Load and clean the task corpus."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .text import normalize_text


@dataclass(frozen=True, slots=True)
class TaskRecord:
    task: str
    normalized: str


@dataclass(frozen=True, slots=True)
class DatasetStats:
    rows_read: int
    tasks: int
    duplicates_removed: int
    empty_removed: int
    source: str


def load_dataset(path: Path) -> tuple[list[TaskRecord], DatasetStats]:
    """Read tasks from a CSV file with a ``task`` column.

    Blank rows and case-insensitive duplicates are dropped so the same subtask
    can never be suggested twice. Order is preserved for deterministic output.
    """

    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Task dataset not found: {path}")

    rows_read = 0
    empty_removed = 0
    duplicates_removed = 0
    seen: set[str] = set()
    records: list[TaskRecord] = []

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = [name.strip().lower() for name in (reader.fieldnames or [])]
        if "task" not in fieldnames:
            raise ValueError(
                f"Dataset {path} must contain a 'task' column (found: {reader.fieldnames})"
            )
        task_field = (reader.fieldnames or [])[fieldnames.index("task")]

        for row in reader:
            rows_read += 1
            raw = (row.get(task_field) or "").strip()
            if not raw:
                empty_removed += 1
                continue
            normalised = normalize_text(raw)
            if normalised in seen:
                duplicates_removed += 1
                continue
            seen.add(normalised)
            records.append(TaskRecord(task=raw, normalized=normalised))

    if not records:
        raise ValueError(f"Dataset {path} does not contain any usable tasks")

    stats = DatasetStats(
        rows_read=rows_read,
        tasks=len(records),
        duplicates_removed=duplicates_removed,
        empty_removed=empty_removed,
        source=str(path),
    )
    return records, stats
