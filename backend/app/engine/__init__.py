"""Recommendation engine package."""

from .dataset import DatasetStats, TaskRecord, load_dataset
from .engine import Suggestion, SuggestionResult, TaskSuggestionEngine
from .text import TextPreprocessor, make_pair_key, normalize_text

__all__ = [
    "DatasetStats",
    "Suggestion",
    "SuggestionResult",
    "TaskRecord",
    "TaskSuggestionEngine",
    "TextPreprocessor",
    "load_dataset",
    "make_pair_key",
    "normalize_text",
]
