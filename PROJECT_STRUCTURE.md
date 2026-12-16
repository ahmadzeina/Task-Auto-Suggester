# Project structure

```
Task Auto-Suggester/
├── backend/
│   ├── app/
│   │   ├── __init__.py              # package version
│   │   ├── main.py                  # FastAPI factory, lifespan, middleware, SPA serving
│   │   ├── config.py                # environment settings + shared limits
│   │   ├── database.py              # SQLite schema and connection helpers
│   │   ├── dependencies.py          # service container used by routers
│   │   ├── logging_setup.py         # logging configuration
│   │   ├── schemas.py               # Pydantic request/response models
│   │   ├── engine/
│   │   │   ├── __init__.py          # public engine exports
│   │   │   ├── text.py              # normalisation, pair keys, spaCy preprocessing
│   │   │   ├── dataset.py           # CSV loading, dedupe, dataset stats
│   │   │   └── engine.py            # embeddings, scoring, threshold, ranking
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── recommendations.py   # engine + history + response shaping
│   │   │   ├── feedback.py          # ratings, adjustments, legacy import, stats
│   │   │   └── history.py           # saved runs, pagination, activity
│   │   └── api/
│   │       ├── __init__.py
│   │       ├── errors.py            # error classes + exception handlers
│   │       ├── routes_suggestions.py
│   │       ├── routes_feedback.py
│   │       ├── routes_history.py
│   │       ├── routes_meta.py       # health, meta, overview, version helper
│   │       └── routes_legacy.py     # original unversioned endpoints
│   ├── data/
│   │   ├── tasks.csv                # committed corpus (2,000 rows, 1 duplicate)
│   │   ├── legacy/                  # original feedback.json + adjustments.json
│   │   └── artifacts/               # optional output of tools/cluster_tasks.py (gitignored)
│   ├── tests/
│   │   ├── conftest.py              # dataset, engine, settings and client fixtures
│   │   ├── test_text_and_dataset.py
│   │   ├── test_engine.py
│   │   ├── test_feedback.py
│   │   └── test_api.py
│   ├── tools/
│   │   └── cluster_tasks.py         # offline K-Means exploration (not used at runtime)
│   ├── pyproject.toml               # pytest + ruff configuration
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── index.html
│   ├── vite.config.ts               # dev server + /api proxy
│   ├── tsconfig.json
│   ├── package.json
│   └── src/
│       ├── main.tsx                 # React entry point
│       ├── App.tsx                  # shell, hash routing
│       ├── types.ts                 # API contracts
│       ├── api/client.ts            # typed fetch client and error handling
│       ├── state/WorkspaceProvider.tsx
│       ├── hooks/useSuggestionFeedback.ts
│       ├── lib/format.ts
│       ├── components/
│       │   ├── Sidebar.tsx
│       │   ├── Composer.tsx
│       │   ├── SuggestionList.tsx
│       │   ├── States.tsx           # loading, empty, error components
│       │   ├── Icons.tsx
│       │   └── Marks.tsx
│       ├── pages/
│       │   ├── WorkspacePage.tsx
│       │   ├── HistoryPage.tsx
│       │   ├── InsightsPage.tsx
│       │   └── AboutPage.tsx
│       └── styles/
│           ├── base.css             # tokens, reset, buttons, inputs
│           └── components.css       # layout and component styles
├── docs/
│   ├── diagrams/original-pipeline.png
│   ├── legacy/                      # original prototype and reference material
│   │   ├── original_main.py
│   │   ├── api-examples.txt
│   │   ├── dataset-prompt.txt
│   │   └── subtasks-rationale.txt
│   └── screenshots/                 # README screenshots
├── README.md
├── ARCHITECTURE.md
├── PROJECT_STRUCTURE.md
├── .env.example
└── .gitignore
```

## Important directories

- **`backend/app/engine`** — the heart of the product. It has no HTTP or database
  knowledge, so it can be tested and reused independently.
- **`backend/app/services`** — application logic and persistence. Routers only
  validate input and serialize output.
- **`backend/app/api`** — HTTP surface, including the backwards-compatible routes.
- **`backend/data`** — corpus and legacy data. `app.db` and clustering artifacts
  are generated and ignored.
- **`frontend/src`** — presentation, state and typed API communication. No mock
  data or hardcoded results.
- **`docs/legacy`** — the original single-file implementation and reference
  material, kept for provenance rather than executed.

## Files intentionally removed during modernization

Verified unreferenced before deletion:

- `tasks.json` — byte-for-byte duplicate of the CSV corpus.
- `clustering_results.json` (17 MB) and `kmeans_model.pkl` — generated artifacts
  not imported by any code; reproducible with `tools/cluster_tasks.py`.
- `feedback.db` — empty legacy SQLite file with an unused schema.
- `__pycache__/` — compiled bytecode.
- `clustering_env/` — duplicate virtual environment.
- `ssss22.PNG`, `ssss22-Photoroom.png` — duplicate product mockups.
- `deepseek_mermaid_*.png` — raw diagram exports (one rendered as missing glyphs).
- `erd.jpg` — an ERD for an unrelated multi-user project schema that was never
  implemented.
- `clustering process.txt` — an AI chat transcript about clustering, not code.
- Root-level `main.py` / `cluster_tasks.py` — superseded by the modular backend;
  the original source is preserved under `docs/legacy/original_main.py`.

The main corpus, legacy feedback data, model configuration and the K-Means
implementation were preserved.
