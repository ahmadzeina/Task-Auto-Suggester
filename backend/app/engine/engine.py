"""Semantic matching engine.

Pipeline (all steps verified against the original implementation):

1. spaCy preprocessing: lemmatise, drop stop words and punctuation.
2. Sentence-Transformer embedding of each corpus task (``all-MiniLM-L6-v2``).
3. Compare a query embedding with the corpus using cosine similarity.
4. Apply per-pair feedback adjustments collected from user feedback.
5. Keep scores at or above the requested threshold, sort descending and return
   the top ``top_k``.

Changes from the original implementation, with reasons:

* embeddings are L2-normalised, so the dot product equals cosine similarity
  and scores are comparable across queries (the original dot product on
  unnormalised vectors inflated scores);
* exact duplicates of the query are skipped so a "subtask" is never the task
  itself;
* tie-breaking is deterministic (score, then task text);
* the query is never embedded as an empty string.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..logging_setup import get_logger
from .dataset import DatasetStats, TaskRecord, load_dataset
from .text import TextPreprocessor, make_pair_key, normalize_text

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class Suggestion:
    rank: int
    task: str
    score: float
    base_score: float
    adjustment: float
    pair_key: str


@dataclass(frozen=True, slots=True)
class SuggestionResult:
    query: str
    top_k: int
    threshold: float
    suggestions: tuple[Suggestion, ...]
    candidates_considered: int
    matches_above_threshold: int
    adjustments_applied: int
    latency_ms: float


class TaskSuggestionEngine:
    """Embedding index + thresholded ranking over the task corpus."""

    def __init__(
        self,
        records: list[TaskRecord],
        embeddings: np.ndarray,
        encoder,
        preprocessor: TextPreprocessor,
        *,
        model_name: str,
        preprocessing: str,
        dataset_stats: DatasetStats,
        load_seconds: float,
    ) -> None:
        if len(records) != len(embeddings):
            raise ValueError("records and embeddings must be aligned")
        self._records = records
        self._embeddings = np.asarray(embeddings, dtype=np.float32)
        self._encoder = encoder
        self._preprocessor = preprocessor
        self.model_name = model_name
        self.preprocessing = preprocessing
        self.dataset_stats = dataset_stats
        self.load_seconds = load_seconds

    # ------------------------------------------------------------------ setup
    @classmethod
    def build(
        cls,
        dataset_path: Path,
        *,
        embedding_model: str = "all-MiniLM-L6-v2",
        spacy_model: str = "en_core_web_sm",
    ) -> TaskSuggestionEngine:
        """Load the corpus and models, then embed every task once."""

        started = time.perf_counter()
        records, stats = load_dataset(dataset_path)
        logger.info("dataset loaded: %s unique tasks", stats.tasks)

        preprocessor = TextPreprocessor(spacy_model)
        processed = preprocessor.preprocess_many(record.task for record in records)
        logger.info("preprocessed %s tasks with spaCy", len(processed))

        from sentence_transformers import SentenceTransformer

        encoder = SentenceTransformer(embedding_model)
        embeddings = encoder.encode(
            processed,
            batch_size=64,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        elapsed = round(time.perf_counter() - started, 2)
        logger.info(
            "engine ready: model=%s tasks=%s dims=%s load=%.2fs",
            embedding_model,
            len(records),
            embeddings.shape[1],
            elapsed,
        )
        return cls(
            records,
            embeddings,
            encoder,
            preprocessor,
            model_name=embedding_model,
            preprocessing=f"spacy:{spacy_model} (lemma, stop words and punctuation removed)",
            dataset_stats=stats,
            load_seconds=elapsed,
        )

    # -------------------------------------------------------------- properties
    @property
    def index_size(self) -> int:
        return len(self._records)

    @property
    def embedding_dim(self) -> int:
        return int(self._embeddings.shape[1])

    @property
    def tasks(self) -> tuple[str, ...]:
        return tuple(record.task for record in self._records)

    # ----------------------------------------------------------------- query
    def _encode_query(self, text: str) -> np.ndarray:
        vector = self._encoder.encode(
            [text],
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return np.asarray(vector, dtype=np.float32)[0]

    def suggest(
        self,
        query: str,
        *,
        top_k: int,
        threshold: float,
        adjustments: Mapping[str, float] | None = None,
        exclude_exact_match: bool = True,
    ) -> SuggestionResult:
        """Rank corpus tasks against ``query``."""

        started = time.perf_counter()
        processed = self._preprocessor.preprocess(query)
        query_vector = self._encode_query(processed)
        base_scores = self._embeddings @ query_vector

        query_normalised = normalize_text(query)
        adjustments = adjustments or {}
        candidates: list[tuple[int, float, float, float]] = []
        considered = 0
        adjusted = 0

        for index, base in enumerate(base_scores):
            record = self._records[index]
            if exclude_exact_match and record.normalized == query_normalised:
                continue
            considered += 1
            base_score = float(base)
            pair_key = make_pair_key(query, record.task)
            adjustment = float(adjustments.get(pair_key, 0.0))
            if adjustment:
                adjusted += 1
            score = min(1.0, max(0.0, base_score + adjustment))
            if score >= threshold:
                candidates.append((index, score, base_score, adjustment))

        candidates.sort(key=lambda item: (-item[1], self._records[item[0]].task.lower()))
        selected = candidates[:top_k]
        suggestions = tuple(
            Suggestion(
                rank=position + 1,
                task=self._records[index].task,
                score=round(score, 6),
                base_score=round(base_score, 6),
                adjustment=round(adjustment, 6),
                pair_key=make_pair_key(query, self._records[index].task),
            )
            for position, (index, score, base_score, adjustment) in enumerate(selected)
        )

        return SuggestionResult(
            query=query.strip(),
            top_k=top_k,
            threshold=threshold,
            suggestions=suggestions,
            candidates_considered=considered,
            matches_above_threshold=len(candidates),
            adjustments_applied=adjusted,
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )
