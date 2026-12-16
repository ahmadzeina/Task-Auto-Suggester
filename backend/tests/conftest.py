from __future__ import annotations

import csv
import sys
from dataclasses import replace
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings, load_settings  # noqa: E402
from app.engine import TaskSuggestionEngine  # noqa: E402

FIXTURE_TASKS = [
    "Schedule weekly team sync",
    "Organize weekly team sync",
    "Reschedule weekly team sync",
    "Prepare weekly team sync agenda",
    "Implement user API",
    "Develop user API",
    "Write unit tests for user API",
    "Update API documentation",
    "Write API documentation",
    "Create UI mockups for dashboard",
    "Design onboarding flow",
    "Configure AWS EC2 instances",
    "Provision AWS EC2 instances",
    "Perform root cause analysis",
    "Prepare quarterly release notes",
    "Review sprint backlog",
    "Migrate database schema",
    "Tune query performance",
    "Audit access permissions",
    "Send meeting minutes to stakeholders",
]


@pytest.fixture(scope="session")
def base_settings() -> Settings:
    return load_settings()


@pytest.fixture(scope="session")
def dataset_path(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("dataset") / "tasks.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["task"])
        writer.writerows([[task] for task in FIXTURE_TASKS])
    return path


@pytest.fixture(scope="session")
def engine(base_settings: Settings, dataset_path: Path) -> TaskSuggestionEngine:
    return TaskSuggestionEngine.build(
        dataset_path,
        embedding_model=base_settings.embedding_model,
        spacy_model=base_settings.spacy_model,
    )


@pytest.fixture()
def settings(base_settings: Settings, tmp_path: Path, dataset_path: Path) -> Settings:
    return replace(
        base_settings,
        dataset_path=dataset_path,
        database_path=tmp_path / "app.db",
        legacy_data_dir=tmp_path / "legacy",
        frontend_dist=tmp_path / "dist",
    )


@pytest.fixture()
def client(settings: Settings, engine: TaskSuggestionEngine):
    from app.main import create_app
    from fastapi.testclient import TestClient

    app = create_app(settings, engine=engine)
    with TestClient(app) as test_client:
        yield test_client
