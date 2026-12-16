"""Orchestrates a suggestion request: engine -> history -> API payload."""

from __future__ import annotations

from typing import Any

from ..engine.engine import TaskSuggestionEngine
from ..logging_setup import get_logger
from .feedback import FeedbackService
from .history import HistoryService

logger = get_logger(__name__)


class RecommendationService:
    def __init__(
        self,
        engine: TaskSuggestionEngine,
        feedback: FeedbackService,
        history: HistoryService,
    ) -> None:
        self._engine = engine
        self._feedback = feedback
        self._history = history

    @property
    def engine(self) -> TaskSuggestionEngine:
        return self._engine

    def suggest(self, *, task: str, top_k: int, threshold: float) -> dict[str, Any]:
        result = self._engine.suggest(
            task,
            top_k=top_k,
            threshold=threshold,
            adjustments=self._feedback.adjustments(),
        )

        run_id: int | None
        try:
            run_id = self._history.record(
                task=result.query,
                top_k=result.top_k,
                threshold=result.threshold,
                suggestions=result.suggestions,
                latency_ms=result.latency_ms,
            )
        except Exception:  # history is secondary: never fail a suggestion over it
            logger.exception("could not persist recommendation run")
            run_id = None

        message = None
        if not result.suggestions:
            message = (
                "No subtasks reached this threshold. Lower the threshold or rephrase the task."
            )

        return {
            "run_id": run_id,
            "query": result.query,
            "top_k": result.top_k,
            "threshold": result.threshold,
            "suggestions": [
                {
                    "rank": suggestion.rank,
                    "task": suggestion.task,
                    "score": suggestion.score,
                    "base_score": suggestion.base_score,
                    "adjustment": suggestion.adjustment,
                }
                for suggestion in result.suggestions
            ],
            "meta": {
                "model": self._engine.model_name,
                "tasks_indexed": self._engine.index_size,
                "candidates_considered": result.candidates_considered,
                "matches_above_threshold": result.matches_above_threshold,
                "adjustments_applied": result.adjustments_applied,
                "latency_ms": result.latency_ms,
            },
            "message": message,
        }
