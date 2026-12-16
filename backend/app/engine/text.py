"""Text normalisation and linguistic preprocessing.

The original pipeline normalised text with spaCy (lowercase lemmas, stop words
and punctuation removed) before embedding it. That behaviour is preserved here,
with two reliability fixes:

* an input whose tokens are all stop words/punctuation falls back to the
  normalised raw text instead of becoming an empty string (which produced an
  all-zero embedding and therefore no matches);
* preprocessing is batched for the corpus and cached for repeated queries.
"""

from __future__ import annotations

import re
import threading
from collections import OrderedDict
from collections.abc import Iterable

_WHITESPACE = re.compile(r"\s+")
_CACHE_LIMIT = 2048


def normalize_text(text: str) -> str:
    """Case-fold, trim and collapse whitespace.

    Used for exact-duplicate detection and stable feedback pair keys, not for
    embedding (the embedding input keeps the user's wording).
    """

    return _WHITESPACE.sub(" ", text).strip().lower()


def make_pair_key(task_a: str, task_b: str) -> str:
    """Order-independent key for a (task, suggestion) pair."""

    first, second = sorted((normalize_text(task_a), normalize_text(task_b)))
    return f"{first}||{second}"


class TextPreprocessor:
    """spaCy lemmatisation with the original stop-word/punctuation filter."""

    def __init__(self, spacy_model: str = "en_core_web_sm") -> None:
        import spacy  # local import keeps lightweight tooling free of spaCy

        self.model_name = spacy_model
        self._nlp = spacy.load(spacy_model)
        self._cache: OrderedDict[str, str] = OrderedDict()
        self._lock = threading.Lock()

    def _tokens_to_text(self, doc, fallback: str) -> str:
        tokens = [
            token.lemma_.lower()
            for token in doc
            if not token.is_stop and not token.is_punct
        ]
        value = " ".join(token for token in tokens if token.strip())
        return value or fallback

    def preprocess(self, text: str) -> str:
        normalised = normalize_text(text)
        if not normalised:
            return ""

        with self._lock:
            cached = self._cache.get(normalised)
            if cached is not None:
                self._cache.move_to_end(normalised)
                return cached

        processed = self._tokens_to_text(self._nlp(text), normalised)

        with self._lock:
            self._cache[normalised] = processed
            if len(self._cache) > _CACHE_LIMIT:
                self._cache.popitem(last=False)
        return processed

    def preprocess_many(self, texts: Iterable[str]) -> list[str]:
        """Batch preprocessing for the corpus (faster than a Python loop)."""

        items = list(texts)
        normalised = [normalize_text(text) for text in items]
        results = [""] * len(items)
        pending = [
            (index, text)
            for index, (text, key) in enumerate(zip(items, normalised, strict=True))
            if key
        ]
        if not pending:
            return results

        # spaCy's nlp.pipe is materially faster than one document at a time.
        docs = self._nlp.pipe([text for _, text in pending], batch_size=64)
        for (index, _), doc in zip(pending, docs, strict=True):
            results[index] = self._tokens_to_text(doc, normalised[index])

        with self._lock:
            for index, _ in pending:
                self._cache[normalised[index]] = results[index]
            while len(self._cache) > _CACHE_LIMIT:
                self._cache.popitem(last=False)
        return results
