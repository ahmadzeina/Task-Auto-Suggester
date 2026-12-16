# Task Auto-Suggester

An intelligent subtask recommendation engine. Describe a task, choose how many
suggestions you want and how strict the match should be, and the app returns the
most relevant subtasks from a corpus of 1,999 project-management tasks — each
with an explainable match score and a feedback loop.

The project started as a single-file FastAPI prototype. This version keeps the
original recommendation approach (sentence embeddings + cosine similarity +
feedback-driven score adjustments) and turns it into a documented, tested
full-stack application with a modern workspace UI.

---

## Problem

Breaking a task into subtasks is repetitive knowledge work. Teams already have a
mental library of recurring actions ("write the API docs", "schedule the sync",
"provision the environment"), but that knowledge is buried in past projects.

Task Auto-Suggester treats the existing task corpus as that library and retrieves
the closest matches semantically, so a user can assemble a subtask list from
real, previously used task descriptions instead of inventing them from scratch.

## Features

- **Semantic subtask search** over 1,999 indexed tasks.
- **Configurable result count** (1–25) and **match threshold** (0–1).
- **Explainable scores**: cosine similarity, applied feedback adjustment, final score.
- **Persistent feedback** (useful / not useful, with an optional note) that adjusts
  future scores for that exact task/subtask pair.
- **Recommendation history** saved automatically, with full result sets.
- **Insights** into feedback volume, useful rate and active score adjustments.
- **Legacy API compatibility** for the original `/suggest-tasks` and
  `/submit-feedback` routes.
- **Interactive API documentation** at `/docs`.

## Screenshots

![Suggestion workspace](docs/screenshots/workspace.png)

![Feedback insights](docs/screenshots/insights.png)

> Screenshots are captured from the running application against the real backend.

---

## Architecture at a glance

```
┌──────────────────────────┐        ┌──────────────────────────────────────────┐
│  React + TypeScript SPA  │  HTTP  │  FastAPI                                 │
│  (Vite, plain CSS)       │ ─────▶ │  routers → services → engine → SQLite    │
└──────────────────────────┘        └──────────────────────────────────────────┘
```

- The SPA is served by FastAPI in production and by Vite (with an API proxy) in development.
- The engine is built once at startup: spaCy preprocessing, then Sentence-Transformer
  embeddings for every corpus task.
- Feedback and recommendation history are stored in SQLite (`backend/data/app.db`).

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full design and
[PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md) for the directory map.

## Recommendation pipeline

1. **Clean the dataset** — duplicate rows are removed (2,000 rows → 1,999 unique tasks).
2. **Preprocess the query** — spaCy lemmatises, removes stop words and punctuation.
   If everything is removed, the normalised raw text is used instead.
3. **Embed** — `all-MiniLM-L6-v2` produces 384-dimensional vectors for the query and
   every corpus task (corpus embedded once at startup, L2-normalised).
4. **Score** — dot product of normalised vectors = cosine similarity for every task.
5. **Adjust** — stored feedback deltas for that pair are added, clamped to 0–1.
6. **Filter & rank** — scores below the threshold are dropped, the rest are sorted
   descending (score, then task text) and cut to `top_k`.

Exact duplicates of the queried task are not returned as their own subtasks.

### What about K-Means?

The original repository contained an offline K-Means clustering script
(`cluster_tasks.py`) and its artifacts. Those artifacts were never loaded by the
API, so clustering is **not** part of the live recommendation pipeline. The
script is preserved, fixed and documented as an analysis tool in
`backend/tools/cluster_tasks.py`. The About page states this explicitly.

### What feedback does

Each rating updates a per-pair adjustment (`+0.05` for useful, `-0.05` for not
useful, capped at ±0.5). The adjustment is added to cosine similarity before
thresholding and ranking. Feedback is persisted and inspectable, but it does
**not** retrain the embedding model or learn a ranker.

## Technologies

| Layer | Stack |
| --- | --- |
| Backend | Python 3.12, FastAPI 0.115, Pydantic 2, Uvicorn |
| NLP / matching | spaCy 3.8 (`en_core_web_sm`), Sentence-Transformers 4.1 (`all-MiniLM-L6-v2`), NumPy |
| Persistence | SQLite (standard library) |
| Frontend | React 19, TypeScript 5.9, Vite 7, hand-written CSS design system |
| Testing | pytest 9, httpx / FastAPI TestClient |

## Getting started

### Prerequisites

- Python 3.12 (the pinned spaCy/torch wheels target it)
- Node.js 20+ and npm
- ~500 MB free disk for PyTorch and the embedding model

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
uvicorn app.main:app --reload --port 8000
```

The first start downloads `all-MiniLM-L6-v2` (~90 MB) from Hugging Face and
caches it locally. Startup takes roughly 15–30 seconds while the models load and
the corpus is embedded; later starts reuse the local model cache.

Verify the API:

```bash
curl http://127.0.0.1:8000/api/v1/health
curl -X POST http://127.0.0.1:8000/api/v1/suggestions \
  -H "Content-Type: application/json" \
  -d '{"task":"Implement user API","top_k":5,"threshold":0.4}'
```

### 2. Frontend (development)

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` to `http://127.0.0.1:8000`.

### 3. Single-server run (production build)

```bash
cd frontend && npm run build
cd ../backend && uvicorn app.main:app --port 8000
```

FastAPI serves the built SPA from `frontend/dist` and mounts the API under
`/api/v1`; open <http://127.0.0.1:8000>.

## Configuration

Configuration is read from environment variables at startup. Defaults are in
[`.env.example`](.env.example); the backend does not auto-load `.env` files, so
export variables in your shell or process manager.

| Variable | Default | Purpose |
| --- | --- | --- |
| `TAS_DATASET_PATH` | `backend/data/tasks.csv` | Task corpus (CSV with a `task` column) |
| `TAS_DATABASE_PATH` | `backend/data/app.db` | SQLite database (created on first start) |
| `TAS_LEGACY_DATA_DIR` | `backend/data/legacy` | One-time import of the old JSON feedback files |
| `TAS_FRONTEND_DIST` | `frontend/dist` | Built SPA served by FastAPI |
| `TAS_EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence-Transformer model |
| `TAS_SPACY_MODEL` | `en_core_web_sm` | spaCy pipeline |
| `TAS_DEFAULT_TOP_K` | `5` | Default suggestion count in the UI |
| `TAS_DEFAULT_THRESHOLD` | `0.45` | Default match threshold |
| `TAS_FEEDBACK_STEP` | `0.05` | Score delta per rating |
| `TAS_MAX_ADJUSTMENT` | `0.5` | Maximum absolute adjustment per pair |
| `TAS_CORS_ORIGINS` | localhost dev origins | Allowed browser origins |
| `TAS_HISTORY_PAGE_SIZE` | `20` | Maximum page size for history |
| `TAS_LOG_LEVEL` | `INFO` | Log verbosity |
| `TAS_ENV` | `development` | Environment label |

No secrets or API keys are required.

## API

Interactive docs: `/docs` · OpenAPI schema: `/openapi.json`.

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/v1/suggestions` | Ranked subtasks for a task (`task`, `top_k`, `threshold`) |
| `POST` | `/api/v1/feedback` | Store a rating (`relevant`/`irrelevant`) with optional comment |
| `GET` | `/api/v1/feedback` | Recent feedback entries |
| `GET` | `/api/v1/feedback/stats` | Totals, useful rate, top pairs, active adjustments |
| `GET` | `/api/v1/history` | Paginated recommendation runs |
| `GET` | `/api/v1/history/{run_id}` | One run with all ranked suggestions |
| `GET` | `/api/v1/overview` | Dashboard summary (engine, dataset, activity) |
| `GET` | `/api/v1/meta` | Engine, dataset, limits and endpoint metadata |
| `GET` | `/api/v1/health` | Liveness plus engine readiness |

### Example

```bash
curl -X POST http://127.0.0.1:8000/api/v1/suggestions \
  -H "Content-Type: application/json" \
  -d '{"task":"Schedule weekly team sync","top_k":3,"threshold":0.5}'
```

```json
{
  "run_id": 2,
  "query": "Schedule weekly team sync",
  "top_k": 3,
  "threshold": 0.5,
  "suggestions": [
    {
      "rank": 1,
      "task": "Organize weekly team sync",
      "score": 0.938,
      "base_score": 0.938,
      "adjustment": 0.0
    }
  ],
  "meta": {
    "model": "all-MiniLM-L6-v2",
    "tasks_indexed": 1999,
    "candidates_considered": 1998,
    "matches_above_threshold": 18,
    "adjustments_applied": 0,
    "latency_ms": 31.2
  },
  "message": null
}
```

Validation errors use a consistent envelope:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The request contains invalid values.",
    "details": [{ "field": "top_k", "message": "Input should be greater than or equal to 1" }]
  }
}
```

### Legacy endpoints

The original single-file API remains available: `POST /suggest-tasks`,
`POST /submit-feedback`, `GET /feedback-stats`, `GET /library-versions`.
They keep their original request/response shapes.

## Data

- `backend/data/tasks.csv` — 2,000 generated project-management tasks (1 duplicate
  removed at load).
- Legacy `feedback.json` / `adjustments.json` — kept in `backend/data/legacy/` and
  imported into SQLite once on first start (existing ratings are preserved).
- `backend/data/app.db` — runtime database, excluded from version control.

To use your own corpus, provide a CSV with a `task` column and point
`TAS_DATASET_PATH` at it, then restart (the index is rebuilt at startup).

## Testing

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

The suite covers preprocessing and fallbacks, dataset cleaning, ranking and
thresholds, top-k limits, feedback adjustments and clamping, legacy migration,
API validation and error envelopes, history persistence, engine-degraded mode,
and the legacy endpoints. Frontend type checking and bundling:

```bash
cd frontend
npm run build
```

## Limitations

- The corpus is synthetic; recommendation quality is bounded by its coverage.
- There is no user accounts layer; feedback and history are workspace-wide.
- Score adjustments are per exact pair, not per user or per semantic cluster.
- The embedding model is general-purpose; domain-specific corpora may need a
  domain-tuned model.
- No ANN index is used: scoring is a dense matrix multiply over 1,999 × 384
  values (tens of milliseconds per query).

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — system design, pipeline, database, decisions.
- [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md) — directory map and responsibilities.
- [docs/legacy/](docs/legacy/) — original prototype, API examples and dataset prompt.
- [docs/diagrams/](docs/diagrams/) — the original pipeline diagram.
