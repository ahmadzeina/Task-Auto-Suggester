# Task Auto-Suggester

> Find the subtasks you *haven't* written down yet.

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Vite](https://img.shields.io/badge/Vite-7-646CFF?logo=vite&logoColor=white)](https://vitejs.dev/)

A full-stack application that uses sentence embeddings and cosine similarity to suggest subtasks for any task you describe. You type *"prepare the quarterly release"* and it returns a ranked list of closely-related subtasks from a corpus of project-management tasks — with a real similarity score behind each one, a feedback loop that re-ranks specific pairs, and history to revisit every set you ever generated.

---

## Screenshots

![Workspace](docs/screenshots/1.png)

<table>
  <tr>
    <td><img src="docs/screenshots/2.png" alt="Projects" /></td>
    <td><img src="docs/screenshots/3.png" alt="History" /></td>
    <td><img src="docs/screenshots/4.png" alt="Insights" /></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/5.png" alt="About the engine" /></td>
    <td><img src="docs/screenshots/6.png" alt="Overview" /></td>
  </tr>
</table>

---

## Features

- **Subtask suggestions** — describe a task in plain language, receive a ranked list of candidate subtasks scored by cosine similarity.
- **Feedback loop** — thumbs-up / thumbs-down on any suggestion records a pair-level adjustment that changes how that exact task/subtask pair scores next time. No model training.
- **History** — every generated set is saved with its ranking, threshold, and scores so a result from yesterday is still there today.
- **Insights** — which pairs receive the most feedback and which adjustments are currently active.
- **Projects, tasks, subtasks** — organize work into projects, break tasks into subtasks, mark subtasks complete, delete anything with a confirmation step.
- **Auth** — JWT-based sign-up and sign-in. Every project/task/subtask belongs to a user.
- **Dashboard** — engine health, activity totals, recent runs at a glance.
- **Orchestrated boot sequence** — the workspace animates in once per session (skipped on refresh), respecting `prefers-reduced-motion`.

---

## How it works

```
   query ──▶ preprocess ──▶ embed ──▶ cosine compare ──▶ adjust ──▶ rank
              (spaCy)      (MiniLM)    vs indexed corpus   (feedback)   ↓
                                                                   suggestions
```

1. **Preprocess** — spaCy lemmatises the input, strips stop words and punctuation, and falls back to normalised text when nothing remains.
2. **Embed** — Sentence-Transformer (`all-MiniLM-L6-v2`, 384 dimensions) converts the query and every corpus task into a vector.
3. **Compare** — cosine similarity between the query and each indexed task. Vectors are normalised, so the dot product is the cosine.
4. **Adjust & rank** — per-pair feedback deltas are added to the cosine score, the threshold filters low scores, and results are sorted with deterministic tie-breaking.

The dataset is a synthetic corpus of project-management tasks (`backend/data/tasks.csv`, ~2,000 rows). Results are only as good as its coverage.

**No learned ranker. No model training.** Feedback changes the score of the *exact* task/subtask pair it was given for. Nothing global is updated. This is the whole recommendation pipeline — there is no hidden second model.

---

## Tech stack

| Layer | Tools |
|---|---|
| **Backend** | FastAPI · Pydantic v2 · SQLAlchemy · sentence-transformers · spaCy |
| **Frontend** | React 19 · TypeScript 5.9 · Vite 7 |
| **Auth** | JWT (OAuth2 password flow) |
| **Database** | SQLite (default) — any SQLAlchemy-supported DB works |
| **Testing** | pytest · httpx |

---

## Getting started

### Prerequisites

- **Python** 3.11 or newer
- **Node.js** 20 or newer
- (Optional) PostgreSQL if you'd rather not use SQLite

### Backend

```bash
cd backend

# Virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt

# spaCy language model (needed for preprocessing)
python -m spacy download en_core_web_sm

# Copy the env template and adjust if needed
cp .env.example .env

# Run the API
uvicorn app.main:app --reload --port 8000
```

The API is now at **http://localhost:8000**. Interactive OpenAPI docs are at **http://localhost:8000/docs**.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

The app is now at **http://localhost:5173**. Requests to `/api/*` are proxied to the backend via `vite.config.ts`.

### First run

1. Open http://localhost:5173
2. Click **Create an account** and register
3. You land on the **Workspace** — describe a task and click **Generate**
4. Try the **Projects** page to organize tasks and subtasks
5. Mark a suggestion **Useful** / **Not useful** to see the feedback loop in action

---

## Project structure

```
.
├── backend/
│   ├── app/
│   │   ├── api/            # Route handlers (auth, feedback, history, meta, ...)
│   │   ├── engine/         # Embedding + similarity (dataset.py, engine.py, text.py)
│   │   ├── services/       # Business logic (auth, projects, tasks, ...)
│   │   ├── auth.py         # JWT + password hashing
│   │   ├── config.py       # Env-driven settings
│   │   ├── database.py     # SQLAlchemy models + session
│   │   ├── dependencies.py # FastAPI dependency injection
│   │   ├── schemas.py      # Pydantic request/response models
│   │   └── main.py         # FastAPI entry point
│   ├── data/
│   │   ├── tasks.csv       # The indexed corpus
│   │   └── legacy/         # Legacy JSON (feedback, adjustments)
│   ├── tests/              # pytest suite
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── api/            # Typed API client (client.ts)
│   │   ├── components/     # Composer, SuggestionList, Sidebar, ...
│   │   ├── hooks/          # useSuggestionFeedback, useBootSequence, ...
│   │   ├── pages/          # Workspace, History, Insights, Projects, ...
│   │   ├── state/          # AuthProvider, WorkspaceProvider
│   │   ├── styles/         # base.css (tokens) + components.css
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.ts
│
├── docs/                   # Screenshots, diagrams, legacy notes
├── README.md
└── .gitignore
```

---

## API

All endpoints except `/auth/*` and `/meta` require `Authorization: Bearer <token>`.

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/auth/register` | Create an account |
| `POST` | `/api/v1/auth/login` | Obtain a JWT |
| `GET` | `/api/v1/auth/me` | Current user |
| `GET` | `/api/v1/meta` | Engine + dataset metadata |
| `GET` | `/api/v1/overview` | Engine + activity summary |
| `POST` | `/api/v1/suggestions` | Generate subtask suggestions |
| `POST` | `/api/v1/feedback` | Submit a rating |
| `GET` | `/api/v1/feedback` | Recent feedback |
| `GET` | `/api/v1/feedback/stats` | Aggregate feedback stats |
| `GET` | `/api/v1/history` | Saved runs (paginated) |
| `GET` | `/api/v1/history/{id}` | A single run with its suggestions |
| `GET` | `/api/v1/projects` | List projects |
| `POST` | `/api/v1/projects` | Create a project |
| `GET` | `/api/v1/projects/{id}` | Get a project |
| `PATCH` | `/api/v1/projects/{id}` | Update a project |
| `DELETE` | `/api/v1/projects/{id}` | Delete a project |
| `GET` | `/api/v1/projects/{id}/tasks` | List tasks in a project |
| `POST` | `/api/v1/projects/{id}/tasks` | Create a task |
| `GET` | `/api/v1/tasks/{id}` | Get a task |
| `PATCH` | `/api/v1/tasks/{id}` | Update a task |
| `DELETE` | `/api/v1/tasks/{id}` | Delete a task |
| `GET` | `/api/v1/tasks/{id}/subtasks` | List subtasks for a task |
| `POST` | `/api/v1/tasks/{id}/subtasks` | Create a subtask |
| `GET` | `/api/v1/subtasks/{id}` | Get a subtask |
| `PATCH` | `/api/v1/subtasks/{id}` | Update a subtask |
| `DELETE` | `/api/v1/subtasks/{id}` | Delete a subtask |

Full request/response schemas are in `backend/app/schemas.py` and rendered at `/docs`.

---

## Configuration

Environment variables (see `backend/app/config.py`):

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | SQLite in `backend/data/` | SQLAlchemy connection string |
| `JWT_SECRET` | *(dev default)* | **Set a random value in production** |
| `JWT_EXPIRE_MINUTES` | `60` | Access token lifetime |
| `MIN_TASK_LENGTH` / `MAX_TASK_LENGTH` | `3` / `200` | Input validation |
| `MIN_TOP_K` / `MAX_TOP_K` | `1` / `25` | Suggestion count bounds |
| `FEEDBACK_STEP` | `0.05` | Adjustment per rating |
| `MAX_ADJUSTMENT` | `0.2` | Cap per task/subtask pair |

Copy `.env.example` to `.env` and override anything you need.

---

## Tests

```bash
cd backend
pytest
```

Covers the engine pipeline, text preprocessing, dataset loading, feedback flow, and API contract.

---

## Design

The interface uses a warm paper palette (`#f5f2ea`), deep ink (`#141419`), and a violet signal (`#5747dd`), paired with **Instrument Serif** for display type and **Inter** for body copy. Design tokens live in `frontend/src/styles/base.css`; component styles in `frontend/src/styles/components.css`.

The workspace plays a one-shot **orchestrated boot sequence** — sidebar slides, headline fades up, placeholder types, numbers count up, right rail cascades. It runs once per browser session and is skipped entirely when `prefers-reduced-motion` is set.

---
