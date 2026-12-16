"""Feedback endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status

from ..dependencies import Services, get_services
from ..schemas import FeedbackCreate, FeedbackOut, FeedbackStats

router = APIRouter(tags=["feedback"])


@router.post(
    "/feedback",
    response_model=FeedbackOut,
    status_code=status.HTTP_201_CREATED,
    summary="Store feedback for a suggestion",
)
def create_feedback(
    payload: FeedbackCreate,
    services: Services = Depends(get_services),
) -> FeedbackOut:
    """Persist a relevant/irrelevant rating with an optional comment.

    The rating also adjusts the stored score for that exact task/suggestion
    pair by the configured step (default 0.05, capped at 0.5 in either
    direction). The embedding model is not retrained.
    """

    entry = services.feedback.submit(
        original_task=payload.original_task,
        suggested_task=payload.suggested_task,
        feedback_type=payload.feedback_type,
        comment=payload.comment,
        run_id=payload.run_id,
        rank=payload.rank,
    )
    return FeedbackOut(**{key: entry[key] for key in FeedbackOut.model_fields})


@router.get("/feedback", response_model=list[FeedbackOut], summary="Recent feedback entries")
def list_feedback(
    limit: int = Query(default=20, ge=1, le=100),
    services: Services = Depends(get_services),
) -> list[FeedbackOut]:
    return [FeedbackOut(**entry) for entry in services.feedback.recent(limit)]


@router.get("/feedback/stats", response_model=FeedbackStats, summary="Feedback statistics")
def feedback_statistics(services: Services = Depends(get_services)) -> FeedbackStats:
    return FeedbackStats(**services.feedback.stats())
