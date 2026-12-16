# Architecture

This document describes the system as implemented in this repository. It is
based on the original prototype's behaviour, with each change from that
prototype called out explicitly.

## System overview

```mermaid
flowchart LR
    subgraph Browser
        UI[React SPA<br/>workspace, history, insights]
    end
    subgraph API[FastAPI]
        R[Routers<br/>/api/v1 + legacy]
        S[Services<br/>recommendations, feedback, history]
        E[Engine<br/>preprocess → embed → score → rank]
        D[(SQLite<br/>feedback, adjustments, runs)]
    end
    Model[[Sentence-Transformer<br/>all-MiniLM-L6-v2]]
    Data[[tasks.csv<br/>1,999 unique tasks]]

    UI -->|fetch JSON| R
    R --> S
    S --> E
    E --> Model
    E --> Data
    S --> D
```

The frontend is a static single-page application. In development Vite serves it
on port 5173 and proxies `/api` to port 8000. In production `npm run build`
produces `frontend/dist`, which FastAPI serves alongside the API.

## Backend structure

| Module | Responsibility |
| --- | --- |
| `app/main.py` | Application factory, lifespan (DB init, migrations, model loading), middleware, static SPA serving |
| `app/config.py` | Environment settings and shared validation limits |
| `app/database.py` | SQLite connection factory, schema, health check |
| `app/engine/text.py` | Text normalisation, feedback pair keys, spaCy preprocessing with cache and batch mode |
| `app/engine/dataset.py` | CSV loading, deduplication, dataset statistics |
| `app/engine/engine.py` | Embedding index, similarity scoring, adjustments, thresholding, ranking |
| `app/services/recommendations.py` | Orchestrates engine + feedback + history for one request |
| `app/services/feedback.py` | Feedback storage, adjustment update, legacy import, statistics |
| `app/services/history.py` | Run persistence, pagination, activity aggregates |
| `app/api/*.py` | HTTP routers, dependencies, error handling |
| `app/schemas.py` | Pydantic request/response contracts |

Services are created in the application lifespan and stored on `app.state`, so
tests can inject a prebuilt engine and a temporary database through
`create_app(settings, engine=..., database=...)`.

## Request lifecycle

1. Request logging middleware records method, path, status and duration.
2. FastAPI validates the body against `SuggestionRequest` (task 3–200 chars,
   `top_k` 1–25, `threshold` 0–1).
3. `RecommendationService.suggest` loads current adjustments, calls the engine,
   stores the run and its ranked items, then shapes the response.
4. Engine execution runs in FastAPI's threadpool because a synchronous endpoint
   performs CPU-bound NumPy work.
5. Failures use one error envelope: `{"error": {"code", "message", "details"}}`.
   A missing engine returns `503 engine_unavailable`; unknown history ids return
   `404 not_found`; validation returns `422 validation_error`.

## Recommendation pipeline

### Preprocessing

`TextPreprocessor` preserves the original spaCy behaviour:

```python
tokens = [token.lemma_.lower() for token in doc
          if not token.is_stop and not token.is_punct]
```

Two reliability fixes:

- **Empty result fallback.** If every token is a stop word or punctuation, the
  normalised raw text is used. The original returned `""`, which the encoder
  turned into a zero vector that could never exceed a positive threshold.
- **Batching and caching.** The corpus is processed with `nlp.pipe` and repeated
  queries are cached (2,048 entries, insertion-order eviction).

### Embedding

- Model: `all-MiniLM-L6-v2`, 384 dimensions.
- Corpus tasks are embedded once at startup from their preprocessed text.
- Vectors are L2-normalised (`normalize_embeddings=True`), so the dot product is
  exactly cosine similarity. The original used an unnormalised dot product,
  which inflated scores and meant a "0.5 threshold" did not correspond to the
  same similarity as cosine. Scores are now comparable across queries and the
  documented 0–1 range has meaning.

### Scoring, adjustment, filtering and ranking

For each indexed task (excluding exact duplicates of the query):

```text
base_score  = cosine(query_vector, task_vector)          # in [-1, 1]
adjustment  = stored_delta[pair_key]                      # learned from feedback
score       = clamp(base_score + adjustment, 0, 1)
keep if score >= threshold
sort by (-score, task.lower())
take top_k
```

- `pair_key` is the two task texts lowercased and whitespace-collapsed, sorted
  and joined with `||`, so `(A, B)` and `(B, A)` share an adjustment.
- Clamping keeps the API contract (`score` in 0–1) and prevents an extreme
  adjustment from producing an invalid score.
- Deterministic tie-breaking makes repeated requests reproducible.
- Exact query matches are excluded so a suggestion is never simply the input
  task. This is applied at the engine level (`exclude_exact_match=True`).

### Result metadata

Each response carries the model, indexed task count, candidates considered,
matches above threshold, how many pairs received an adjustment, and latency.
History rows store `result_count`, average score and latency per run.

### Clustering

`cluster_tasks.py` in the original project embedded the corpus, ran K-Means with
10 clusters, extracted noun/verb keyword labels and saved 17 MB of artifacts
(`clustering_results.json`, `kmeans_model.pkl`). **No API code imported those
files**, so clustering never influenced recommendations.

The script is preserved as `backend/tools/cluster_tasks.py` (fixed import,
compact report, optional embeddings) and documented as offline analysis. Any
future cluster-based retrieval would be a new feature, not a restoration.

## Database

SQLite, created at `backend/data/app.db` (configurable). WAL mode, foreign keys
enabled, one connection per operation.

```mermaid
erDiagram
    recommendation_runs ||--o{ recommendation_items : contains
    recommendation_runs ||--o{ feedback : optional_link
    adjustments {
        TEXT pair_key PK
        REAL delta
        TEXT updated_at
    }
    feedback {
        INTEGER id PK
        TEXT original_task
        TEXT suggested_task
        TEXT pair_key
        TEXT feedback_type
        TEXT comment
        INTEGER run_id FK
        INTEGER rank
        TEXT created_at
    }
    recommendation_runs {
        INTEGER id PK
        TEXT task
        INTEGER top_k
        REAL threshold
        INTEGER result_count
        REAL avg_score
        REAL latency_ms
        TEXT created_at
    }
    recommendation_items {
        INTEGER id PK
        INTEGER run_id FK
        INTEGER rank
        TEXT task
        REAL score
        REAL base_score
        REAL adjustment
    }
```

Notes:

- `feedback.feedback_type` is constrained to `relevant` / `irrelevant`.
- `feedback.run_id` is nullable because legacy feedback has no run; deleting a run
  sets it to `NULL`.
- `adjustments` stores only the current cumulative delta per pair; the history of
  individual ratings lives in `feedback`.
- Indexes cover pair lookups, feedback/run recency and run items.

### Legacy migration

On startup, if `feedback` is empty, `feedback.json` is imported; if `adjustments`
is empty, `adjustments.json` is imported. Adjustment keys are re-normalised with
the live pair-key function, because the original files mixed capitalisation.
The import is idempotent and the original files stay in `backend/data/legacy/`.

## Feedback workflow

1. The UI posts `original_task`, `suggested_task`, `feedback_type`, optional
   `comment`, and optionally `run_id` + `rank`.
2. `FeedbackService` inserts a row and updates the cumulative adjustment:
   `delta = clamp(delta ± 0.05, -0.5, 0.5)`.
3. The next suggestion request loads all adjustments once and applies the
   matching pair delta to its base score.
4. `GET /api/v1/feedback/stats` exposes totals, useful rate, most-rated pairs and
   the strongest active adjustments.

Feedback does not train or fine-tune the embedding model. It is a transparent,
inspectable re-ranking signal scoped to exact pairs.

## Frontend architecture

- `src/api/client.ts` — typed fetch wrapper, `ApiError` with status/code/details.
- `src/state/WorkspaceProvider.tsx` — form state, request status, results,
  metadata and overview refresh. No global store library.
- `src/pages/*` — Workspace, History, Insights, About.
- `src/components/*` — Sidebar, Composer, SuggestionList, states, icons.
- `src/hooks/useSuggestionFeedback.ts` — per-suggestion feedback lifecycle.
- `src/styles/base.css` — design tokens, reset, buttons, inputs, spinner.
- `src/styles/components.css` — layout and component styles.

Design decisions: warm neutral canvas with white cards, one blue accent, subtle
borders and shadows, 8 px spacing rhythm, restrained radii. Asana was a reference
for workspace layout and hierarchy, not for branding or copied assets. No CSS
framework is used, which keeps the bundle small and the design system explicit.

Hash routing (`#/workspace`, `#/history`, …) avoids a router dependency and works
when the SPA is served from any static path.

## Design decisions and trade-offs

| Decision | Rationale |
| --- | --- |
| Keep FastAPI + sentence-transformers | The original engine works and is the product's core; replacing it would discard verified behaviour |
| Normalise embeddings | Makes scores true cosine similarity and thresholds meaningful |
| Exclude exact query match | A subtask identical to the parent task adds no value |
| SQLite over JSON files | Atomic writes, indexing, history and concurrent reads; no new infrastructure |
| Compute history + stats server-side | Real data only; the UI does not fabricate activity |
| Legacy endpoints retained | Existing scripts keep working; new clients use `/api/v1` |
| Clustering kept offline | It never affected recommendations; documenting it honestly is better than pretending it does |
| No auth layer | Not part of the original concept; avoids implying multi-user support |
| One model loaded at startup | Amortises load time; startup reports readiness through `/health` |

## Performance

- Corpus embedding: ~14 s for 1,999 tasks on the development machine (startup only).
- Query scoring: dense `1999 × 384` matrix multiply, ~25–40 ms including
  preprocessing and encoding on CPU.
- Index memory: ~3 MB for the embedding matrix.
- Startup readiness takes ~19 s with a warm model cache; the API stays up and
  reports `degraded` if model loading fails.

## Error handling and observability

- Structured logs for startup, database readiness, migration counts, engine
  build metrics, every request, and unhandled exceptions.
- Consistent JSON errors with machine-readable codes.
- `/api/v1/health` reports database connectivity and engine readiness separately.
- Engine failure does not crash the process; suggestion endpoints return `503`
  with an actionable message.

## Extension points (not implemented)

- Re-ranking using aggregated feedback beyond exact pairs (e.g. per cluster).
- Approximate nearest-neighbour index if the corpus grows beyond memory-friendly
  dense scoring.
- Optional user accounts so feedback and history are scoped per user.
- Learning-to-rank over feedback signals.

Each would require new code and tests; none is claimed by this version.
