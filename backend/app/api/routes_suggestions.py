"""Suggestion endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ..dependencies import Services, get_services
from ..schemas import SuggestionRequest, SuggestionResponse
from .errors import EngineUnavailable

router = APIRouter(tags=["suggestions"])


def require_recommendations(services: Services):
    if services.recommendations is None:
        raise EngineUnavailable(
            "The recommendation engine is not available. "
            f"Reason: {services.engine_error or 'model not loaded'}."
        )
    return services.recommendations


@router.post(
    "/suggestions",
    response_model=SuggestionResponse,
    summary="Generate ranked subtask suggestions",
    responses={422: {"description": "Invalid request"}, 503: {"description": "Engine unavailable"}},
)
def create_suggestions(
    payload: SuggestionRequest,
    services: Services = Depends(get_services),
) -> SuggestionResponse:
    """Return up to ``top_k`` corpus tasks whose similarity to ``task`` meets ``threshold``.

    Results are ranked by final score (cosine similarity plus any feedback
    adjustment) in descending order. Exact duplicates of the query are skipped.
    """

    recommendations = require_recommendations(services)
    result = recommendations.suggest(
        task=payload.task, top_k=payload.top_k, threshold=payload.threshold
    )
    return SuggestionResponse(**result)
