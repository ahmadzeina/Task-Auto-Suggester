"""Backwards-compatible endpoints from the original single-file API.

The original frontend (and any saved scripts) used these unversioned routes, so
they keep working with the same request and response shapes. New integrations
should use the ``/api/v1`` routes.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from ..config import MAX_TOP_K, MIN_TOP_K
from ..dependencies import Services, get_services
from ..schemas import (
    LegacyFeedbackRequest,
    LegacyFeedbackStats,
    LegacyPairStat,
    LegacySuggestionRequest,
    LegacySuggestionResponse,
)
from .errors import ApiError
from .routes_meta import library_versions as _library_versions
from .routes_suggestions import require_recommendations

router = APIRouter(tags=["legacy"], include_in_schema=False)


@router.post("/suggest-tasks", response_model=LegacySuggestionResponse)
def suggest_tasks_legacy(
    payload: LegacySuggestionRequest,
    services: Services = Depends(get_services),
) -> LegacySuggestionResponse:
    task = payload.task.strip()
    if not task:
        raise ApiError("Task description must not be empty.")
    top_k = max(MIN_TOP_K, min(MAX_TOP_K, payload.top_k))
    threshold = max(0.0, min(1.0, payload.threshold))

    recommendations = require_recommendations(services)
    result = recommendations.suggest(task=task, top_k=top_k, threshold=threshold)
    return LegacySuggestionResponse(
        suggestions=[suggestion["task"] for suggestion in result["suggestions"]],
        message=result["message"],
    )


@router.post("/submit-feedback")
def submit_feedback_legacy(
    payload: LegacyFeedbackRequest,
    services: Services = Depends(get_services),
) -> dict[str, str]:
    if payload.feedback_type not in {"relevant", "irrelevant"}:
        raise ApiError("feedback_type must be 'relevant' or 'irrelevant'.")
    services.feedback.submit(
        original_task=payload.original_task.strip(),
        suggested_task=payload.suggested_task.strip(),
        feedback_type=payload.feedback_type,
    )
    return {"message": "Feedback submitted successfully."}


@router.get("/feedback-stats", response_model=LegacyFeedbackStats)
def feedback_stats_legacy(services: Services = Depends(get_services)) -> LegacyFeedbackStats:
    stats = services.feedback.stats()
    return LegacyFeedbackStats(
        total_feedback=stats["total_feedback"],
        relevant_count=stats["relevant_count"],
        irrelevant_count=stats["irrelevant_count"],
        top_feedback_pairs=[
            LegacyPairStat(task_pair="||".join(pair["tasks"]), count=pair["count"])
            for pair in stats["top_feedback_pairs"]
        ],
    )


@router.get("/library-versions")
def library_versions_legacy() -> dict[str, Any]:
    return _library_versions()
