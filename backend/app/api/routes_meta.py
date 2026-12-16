"""System, engine metadata and dashboard overview endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from .. import __version__
from ..config import (
    MAX_TASK_LENGTH,
    MAX_TOP_K,
    MIN_TASK_LENGTH,
)
from ..dependencies import Services, get_services
from ..schemas import (
    ActivityStats,
    DatasetInfo,
    EndpointInfo,
    EngineInfo,
    HealthResponse,
    LimitsInfo,
    MetaResponse,
    OverviewResponse,
)

router = APIRouter(tags=["system"])

APPLICATION_NAME = "Task Auto-Suggester"
DESCRIPTION = (
    "An intelligent task assistant that finds the most relevant subtasks for a "
    "task description using sentence embeddings, cosine similarity, a "
    "configurable threshold and feedback-driven score adjustments."
)
EXAMPLE_TASKS = (
    "Schedule weekly team sync",
    "Implement user API",
    "Update API documentation",
    "Create UI mockups for dashboard",
    "Configure AWS EC2 instances",
)


def _engine_info(services: Services) -> EngineInfo:
    engine = services.engine
    if engine is None:
        return EngineInfo(
            ready=False,
            model=services.settings.embedding_model,
            tasks_indexed=0,
            embedding_dim=0,
            preprocessing="",
            load_seconds=0.0,
            error=services.engine_error or "engine not initialized",
        )
    return EngineInfo(
        ready=True,
        model=engine.model_name,
        tasks_indexed=engine.index_size,
        embedding_dim=engine.embedding_dim,
        preprocessing=engine.preprocessing,
        load_seconds=engine.load_seconds,
        error=None,
    )


def _dataset_info(services: Services) -> DatasetInfo:
    engine = services.engine
    if engine is None:
        return DatasetInfo(
            source=str(services.settings.dataset_path),
            tasks=0,
            rows_read=0,
            duplicates_removed=0,
            empty_removed=0,
        )
    stats = engine.dataset_stats
    return DatasetInfo(
        source=stats.source,
        tasks=stats.tasks,
        rows_read=stats.rows_read,
        duplicates_removed=stats.duplicates_removed,
        empty_removed=stats.empty_removed,
    )


def _limits(services: Services) -> LimitsInfo:
    settings = services.settings
    return LimitsInfo(
        default_top_k=settings.default_top_k,
        max_top_k=MAX_TOP_K,
        min_task_length=MIN_TASK_LENGTH,
        max_task_length=MAX_TASK_LENGTH,
        default_threshold=settings.default_threshold,
        feedback_step=settings.feedback_step,
        max_adjustment=settings.max_adjustment,
    )


@router.get("/health", response_model=HealthResponse, summary="Liveness and engine readiness")
def health(services: Services = Depends(get_services)) -> HealthResponse:
    database_ok = services.database.ping()
    engine = _engine_info(services)
    return HealthResponse(
        status="ok" if database_ok and engine.ready else "degraded",
        database=database_ok,
        engine=engine,
    )


@router.get("/meta", response_model=MetaResponse, summary="Engine, dataset and limits metadata")
def meta(services: Services = Depends(get_services)) -> MetaResponse:
    return MetaResponse(
        name=APPLICATION_NAME,
        version=__version__,
        description=DESCRIPTION,
        engine=_engine_info(services),
        dataset=_dataset_info(services),
        limits=_limits(services),
        examples=list(EXAMPLE_TASKS),
        endpoints=[
            EndpointInfo(
                method="POST",
                path="/api/v1/suggestions",
                description="Generate ranked subtask suggestions.",
            ),
            EndpointInfo(
                method="POST",
                path="/api/v1/feedback",
                description="Submit relevant/irrelevant feedback for a suggestion.",
            ),
            EndpointInfo(
                method="GET",
                path="/api/v1/feedback/stats",
                description="Aggregated feedback statistics and score adjustments.",
            ),
            EndpointInfo(
                method="GET",
                path="/api/v1/history",
                description="Previously generated recommendation runs.",
            ),
            EndpointInfo(
                method="GET",
                path="/api/v1/overview",
                description="Dashboard summary of activity and engine state.",
            ),
            EndpointInfo(
                method="GET",
                path="/api/v1/meta",
                description="Engine, dataset and configuration metadata.",
            ),
        ],
    )


@router.get("/overview", response_model=OverviewResponse, summary="Dashboard overview")
def overview(services: Services = Depends(get_services)) -> OverviewResponse:
    return OverviewResponse(
        engine=_engine_info(services),
        dataset=_dataset_info(services),
        activity=ActivityStats(**services.history.activity()),
    )


def library_versions() -> dict[str, Any]:
    """Dependency versions, kept for the original ``/library-versions`` endpoint."""

    from importlib import metadata

    report: dict[str, Any] = {}
    for package in ("fastapi", "pydantic", "sentence-transformers", "numpy", "spacy", "torch"):
        try:
            report[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            report[package] = "not installed"
    return report
