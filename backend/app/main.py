"""FastAPI application factory and entry point.

Run locally from the ``backend`` directory:

    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .api import (
    routes_feedback,
    routes_history,
    routes_legacy,
    routes_meta,
    routes_suggestions,
    routes_auth,
    routes_projects,
    routes_tasks,
    routes_subtasks,
)
from .api.errors import register_exception_handlers
from .config import Settings, load_settings
from .database import Database
from .dependencies import Services
from .engine import TaskSuggestionEngine
from .logging_setup import configure_logging, get_logger
from .services import (
    AuthService,
    FeedbackService,
    HistoryService,
    ProjectService,
    RecommendationService,
    TaskService,
)

logger = get_logger(__name__)


def _build_services(
    settings: Settings,
    database: Database,
    engine: TaskSuggestionEngine | None,
    engine_error: str | None,
) -> Services:
    feedback = FeedbackService(
        database,
        step=settings.feedback_step,
        max_adjustment=settings.max_adjustment,
        legacy_dir=settings.legacy_data_dir,
    )
    history = HistoryService(database, page_size=settings.history_page_size)
    recommendations = (
        RecommendationService(engine, feedback, history) if engine is not None else None
    )
    auth = AuthService(database)
    projects = ProjectService(database)
    tasks = TaskService(database)
    return Services(
        settings=settings,
        database=database,
        engine=engine,
        engine_error=engine_error,
        feedback=feedback,
        history=history,
        recommendations=recommendations,
        auth=auth,
        projects=projects,
        tasks=tasks,
    )


def create_app(
    settings: Settings | None = None,
    *,
    engine: TaskSuggestionEngine | None = None,
    engine_error: str | None = None,
    database: Database | None = None,
) -> FastAPI:
    """Build the application.

    ``engine``/``database`` can be injected by tests; production callers use the
    defaults and let the lifespan load models and the dataset.
    """

    settings = settings or load_settings()
    configure_logging(settings.log_level)
    database = database or Database(settings.database_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        database.initialize()
        active_engine = app.state.engine_override
        active_error = app.state.engine_error_override

        # Legacy feedback JSON files are imported before serving traffic.
        bootstrap = _build_services(settings, database, active_engine, active_error)
        await asyncio.to_thread(bootstrap.feedback.migrate_legacy_files)

        if active_engine is None and active_error is None:
            try:
                active_engine = await asyncio.to_thread(
                    TaskSuggestionEngine.build,
                    settings.dataset_path,
                    embedding_model=settings.embedding_model,
                    spacy_model=settings.spacy_model,
                )
            except Exception as exc:  # keep the API up and report a degraded engine
                logger.exception("recommendation engine failed to initialize")
                active_error = f"{type(exc).__name__}: {exc}"

        app.state.services = _build_services(settings, database, active_engine, active_error)
        logger.info(
            "API ready | engine=%s | database=%s",
            "ready" if active_engine is not None else f"unavailable ({active_error})",
            database.path,
        )
        yield

    app = FastAPI(
        title="Task Auto-Suggester API",
        version=__version__,
        description=(
            "Semantic subtask suggestions with configurable thresholds and "
            "feedback-driven score adjustments."
        ),
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine_override = engine
    app.state.engine_error_override = engine_error
    app.state.services = _build_services(settings, database, engine, engine_error)

    register_exception_handlers(app)

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_credentials=False,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["X-Process-Time-Ms"],
        )

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - started) * 1000
        if not request.url.path.startswith(("/assets", "/docs", "/redoc", "/openapi")):
            logger.info(
                "%s %s -> %s (%.1f ms)",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
        response.headers["X-Process-Time-Ms"] = f"{duration_ms:.1f}"
        return response

    app.include_router(routes_suggestions.router, prefix="/api/v1")
    app.include_router(routes_feedback.router, prefix="/api/v1")
    app.include_router(routes_history.router, prefix="/api/v1")
    app.include_router(routes_meta.router, prefix="/api/v1")
    app.include_router(routes_auth.router, prefix="/api/v1")
    app.include_router(routes_projects.router, prefix="/api/v1")
    app.include_router(routes_tasks.router, prefix="/api/v1")
    app.include_router(routes_subtasks.router, prefix="/api/v1")
    app.include_router(routes_legacy.router)

    _mount_frontend(app, settings)
    return app


def _mount_frontend(app: FastAPI, settings: Settings) -> None:
    """Serve the built React app when ``frontend/dist`` exists."""

    dist = settings.frontend_dist
    index_file = dist / "index.html"

    @app.get("/", include_in_schema=False)
    def root():
        if index_file.exists():
            return FileResponse(index_file)
        return JSONResponse(
            {
                "name": "Task Auto-Suggester API",
                "version": __version__,
                "docs": "/docs",
                "health": "/api/v1/health",
            }
        )

    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
            return JSONResponse(
                {"error": {"code": "not_found", "message": "Not found"}}, status_code=404
            )
        candidate = (dist / full_path).resolve()
        resolved_dist = dist.resolve()
        if candidate.is_file() and resolved_dist in candidate.parents:
            return FileResponse(candidate)
        if index_file.exists():
            return FileResponse(index_file)
        return JSONResponse(
            {"error": {"code": "not_found", "message": "Frontend build not found"}},
            status_code=404,
        )


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
